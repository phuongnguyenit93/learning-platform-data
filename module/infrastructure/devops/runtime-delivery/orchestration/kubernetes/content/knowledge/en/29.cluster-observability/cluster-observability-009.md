# Giới hạn cardinality, thời hạn lưu và chi phí dữ liệu quan sát

> **Chương:** Quan sát hệ thống  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Phạm vi:** Quan sát hoạt động Kubernetes qua metrics, logs, traces và Events; quản lý số lượng chuỗi dữ liệu, tốc độ phát sinh, thời gian lưu giữ và ngân sách tài nguyên; vẫn bảo đảm phát hiện sự cố, chẩn đoán workload và vận hành an toàn theo trạng thái mong muốn.

Trong Kubernetes, một Deployment có thể chạy hàng chục replicas, một HPA tạo và thu hồi Pods liên tục, DaemonSets thu thập thông tin trên mọi node và các controllers tạo Events theo thời gian thực. Nếu cứ **thu thập mọi nhãn, mọi dòng log và mọi span, lưu vô thời hạn**, hệ thống quan sát có thể trở thành thành phần gây nghẽn chính: Prometheus tốn RAM, remote-write bị backlog, log pipeline làm đầy disk/network, tracing backend vượt ngân sách, dashboard chậm và cảnh báo đến trễ.

Ngược lại, giảm dữ liệu sai chỗ cũng nguy hiểm: drop metric SLO khiến mất cảnh báo, sample traces quá mạnh làm biến mất giao dịch lỗi, retention logs quá ngắn khiến không thể điều tra một sự cố hoặc xóa audit logs đang cần cho quy định pháp lý. Bài này tập trung vào **cân bằng ba mục tiêu cùng lúc**:

1. **Đủ tín hiệu:** phát hiện bất thường và trả lời câu hỏi vận hành đúng lúc.
2. **Chi phí có giới hạn:** có ngân sách cho ingest, storage, query, network và thời gian giữ dữ liệu.
3. **An toàn và kiểm chứng:** dữ liệu nhạy cảm được bảo vệ; cấu hình có owner, GitOps, kiểm thử và lộ trình rollback.

Không có một lệnh `kubectl` nào đặt “quota cardinality” cho toàn bộ Prometheus, Loki, Tempo, Jaeger hoặc observability SaaS theo cách thống nhất. Kubernetes `ResourceQuota` chỉ quản lý những tài nguyên mà nó hỗ trợ; **hạn mức telemetry thực** thường cần thực thi tại instrumentation, collector, scraper, gateway hoặc backend.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò và cấu trúc **metrics, logs, traces, Kubernetes Events**; phân biệt telemetry phục vụ vận hành với audit evidence.
2. Tính ước lượng **series cardinality** từ metric name và tổ hợp labels; nhận ra nhãn gây bùng nổ như `user_id`, `request_id`, `pod_uid`, URL/path nguyên bản.
3. Phân biệt **active series**, **series churn**, **samples/second**, **label cardinality**, **native/classic histogram** và **query cardinality**.
4. Chọn nhãn metric có giới hạn: HTTP route template thay raw URL, trạng thái có tập giá trị hữu hạn, workload identity có chủ đích.
5. Hiểu các điểm xử lý dữ liệu trong Prometheus: instrumentation, service discovery, `relabel_configs`, `metric_relabel_configs`, sample/label limits, recording rules và `write_relabel_configs`.
6. Thiết kế collectors và OpenTelemetry pipelines với filter/transform/batch/sampling phù hợp, bảo vệ tín hiệu quan trọng.
7. Chọn retention theo nhu cầu: dữ liệu nóng/chi tiết, dữ liệu tổng hợp dài hạn, traces/errors, security audit và compliance.
8. Lập mô hình chi phí theo ingest bytes, samples, active series, storage, index, query, egress và replication mà không nhầm dung lượng raw với hóa đơn thực.
9. Áp dụng ngân sách và attribution theo cluster/namespace/service/team, với alerts trước khi vượt hạn mức.
10. Biết cách debug Prometheus OOM, remote-write backlog, log ingestion throttling, metrics cardinality spike và dashboard queries quá nặng.
11. Làm bài thực hành **không tạo tải**: tính series/samples/log/traces từ fixtures nhỏ, xem ví dụ cấu hình và lập kế hoạch giảm cardinality có kiểm chứng.
12. Dùng runbook, case study, bài tập và checklist để quản lý telemetry như một tài nguyên dùng chung được version hóa.

## 1. Kiến trúc dữ liệu quan sát trong Kubernetes

### 1.1. Bốn loại tín hiệu cần phân biệt

| Dạng | Cấu trúc chính | Dùng để trả lời | Đặc điểm chi phí |
| --- | --- | --- | --- |
| **Metrics** | Số đo theo thời gian, metric name và labels | “Tỷ lệ lỗi, latency p99, CPU, queue depth thay đổi thế nào?” | Active series, số samples, label index và chi phí query |
| **Logs** | Bản ghi sự kiện dạng text/JSON kèm timestamp/context | “Request hoặc Pod đã báo lỗi gì?” | Bytes ingest, indexing, retention, full-text queries |
| **Traces** | Spans liên kết theo trace ID, parent/child, attributes | “Yêu cầu đi qua những dịch vụ nào, chậm ở đâu?” | Số spans, kích thước attributes/events, sampling, search/index |
| **Kubernetes Events** | API objects ghi nhận thay đổi/sự kiện từ components | “Vì sao Pod Pending, FailedScheduling, FailedMount?” | Object churn ở control plane, retention ngắn, API list/watch |

**Không hoán đổi trực tiếp các dạng này.** Metrics tốt cho cảnh báo SLO và xu hướng, logs cung cấp chi tiết thông điệp, traces biểu diễn đường đi phân tán, Events hỗ trợ phân tích lifecycle Kubernetes. Một trường `trace_id` trong metric label có thể giúp liên kết từng request, nhưng thường làm **cardinality tăng cực lớn**; thay vào đó dùng exemplars, trace links hoặc structured logs theo thiết kế hệ thống.

### 1.2. Một đường dữ liệu điển hình

~~~mermaid
flowchart LR
    APPS["Pods / applications"] --> M["Metrics endpoints"]
    APPS --> L["stdout/stderr / structured logs"]
    APPS --> T["OpenTelemetry spans"]
    NODE["kubelet/cAdvisor/node exporters"] --> M
    KSM["kube-state-metrics"] --> M
    API["Kubernetes API/Events"] --> C["Event collector"]
    M --> P["Prometheus / metrics agent"]
    L --> LC["Log collector"]
    T --> OT["OTel Collector"]
    P --> MQ["Metrics TSDB / remote write"]
    LC --> LQ["Log backend"]
    OT --> TQ["Trace backend"]
    C --> EQ["Event/audit destination"]
    MQ --> D["Dashboards / alerts / SLO"]
    LQ --> D
    TQ --> D
    EQ --> D
~~~

Đường đi thực có thể khác: Prometheus tự lưu TSDB local và/hoặc remote-write; OTel Collector có thể thu cả metrics/logs/traces; log backend có thể index labels theo tenant; SaaS tính phí theo bytes, samples hoặc active series. **Xác nhận kiến trúc đang dùng** trước khi áp một công thức chi phí.

### 1.3. Chi phí không chỉ là ổ đĩa

Một đợt bùng nổ telemetry có thể làm tăng:

- **CPU:** parse, transform, nén, index, query và alerts.
- **RAM:** active time series, labels, queues, caches, high-cardinality aggregation.
- **Disk:** TSDB blocks/WAL, log files, traces storage, local buffers.
- **Network:** scrape/export, remote-write, cross-region egress, log/traces shipping.
- **Backend:** ingest workers, index/shards, query replicas, retention và replication.
- **Độ tin cậy:** data loss, dropped samples, query timeouts, paging alerts bị thiếu.
- **Bảo mật:** PII/token lọt vào labels/log bodies/tracing attributes và tồn tại quá hạn.

Một Pod được cấp 100m CPU vẫn có thể phát lượng logs hoặc metric series làm backend chung phải scale. ResourceQuota cho Pod CPU/RAM **không tự đặt mức trần đầu ra telemetry của Pod đó**.

### 1.4. Ba câu hỏi trước khi thêm một tín hiệu

1. **Quyết định vận hành nào** cần dữ liệu này? Cảnh báo SLO, capacity planning, incident response hay audit?
2. **Độ phân giải cần bao nhiêu?** Từng request, từng Pod, từng HTTP route, mỗi 15 giây, mỗi phút hay chỉ báo cáo theo ngày?
3. **Ai trả chi phí và có quyền truy cập?** Owner, lưu bao lâu, chứa PII không, có query thường xuyên không?

Không biết cách dùng, thời hạn và owner thì chưa nên bật log DEBUG hoặc thêm một label giá trị không giới hạn ở production.

## 2. Cardinality của metrics: định nghĩa và phép tính

### 2.1. Time series trong Prometheus là gì?

Một time series được xác định bởi **metric name và tập cặp label name/value**. Ví dụ:

~~~text
http_server_requests_total{
  service="checkout",
  method="GET",
  route="/orders/{id}",
  status_code="200",
  cluster="staging-a"
}
~~~

Tổ hợp giá trị trên là **một series**. Nếu `route` hay `status_code` đổi, đó có thể là series khác. Mỗi lần scrape thu sample mới của cùng series không tự làm tăng **số series** nếu labels giữ nguyên; nó làm tăng **số samples**.

### 2.2. Cardinality của một label và của tổ hợp

Giả sử metric có:

~~~text
service:       3 giá trị
method:        4 giá trị
route:        20 giá trị
status_code:   6 giá trị
cluster:       2 giá trị
~~~

Nếu mọi tổ hợp đều có dữ liệu, trần lý thuyết:

\[
N_{\text{series}} \le 3\times4\times20\times6\times2=2{,}880.
\]

Đây là **trần theo tích các tập giá trị**, không phải số series thực bắt buộc. Một số service không có mọi route/method/status code; giá trị thực có thể thấp hơn. Nhưng phép tính cho thấy label dimension mới có thể nhân số series nhiều lần.

### 2.3. Khi `request_id` làm bùng nổ

Thêm label `request_id` có 100.000 giá trị trong cửa sổ quan sát. Nếu mỗi request gắn riêng ID vào metric:

~~~text
Trước:  một tập ít tổ hợp method/route/status
Sau:    mỗi request có thể tạo một series mới
~~~

Không nên lấy `2.880×100.000` làm **con số thực chắc chắn** nếu request ID tương quan với route/method; nhưng **nguy cơ có hàng chục hoặc hàng trăm nghìn series mới** là có thật. Metrics không được thiết kế để dùng `request_id` như khóa truy xuất từng giao dịch.

Đặt ID vào trace span/log record có retention và quyền truy cập phù hợp; metric giữ nhãn ít giá trị:

~~~text
service, route_template, method, status_class
~~~

### 2.4. Cardinality khác tốc độ phát sinh series

Hai khái niệm:

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Active series** | Những chuỗi hiện đang được TSDB/backend theo dõi ở một cửa sổ đo | 200.000 series đang có samples |
| **Series churn** | Tốc độ tạo/xuất hiện rồi biến mất series | 5.000 Pod UID mới mỗi 10 phút |
| **Samples/s** | Tốc độ ghi samples của các series | 200.000 series × scrape 15s ≈ 13.333 samples/s |
| **Unique label values** | Số giá trị khác nhau của một label | 50.000 `user_id` values |
| **Total series over time** | Số tổ hợp từng xuất hiện trong retention | Có thể lớn hơn active series rất nhiều |

Một hệ thống có 30.000 active series nhưng mỗi giờ tạo 200.000 series ngắn hạn vẫn có thể chịu chi phí **WAL/index churn, metadata, compaction** cao. Vì vậy chỉ báo “active series dưới ngưỡng” có thể bỏ lỡ vấn đề.

### 2.5. Số sample phụ thuộc scrape interval

Nếu có 100.000 series ổn định, scrape mỗi 15 giây:

\[
\text{Samples/day}=100{,}000\times\frac{86{,}400}{15}
=576{,}000{,}000.
\]

Nếu scrape mỗi 60 giây với cùng active series:

\[
100{,}000\times\frac{86{,}400}{60}=144{,}000{,}000.
\]

Giảm scrape frequency từ 15s xuống 60s giảm số samples lý thuyết 4 lần **nếu số series và scrape success giữ nguyên**, nhưng **không giảm số active series theo cùng tỷ lệ**. Nó có thể làm giảm độ phân giải, phát hiện peak ngắn và chất lượng alert. Không tùy tiện tăng interval cho tín hiệu SLO critical.

### 2.6. Classic histogram có hệ số nhân

Metric latency dạng classic histogram có các series như:

~~~text
http_request_duration_seconds_bucket{le="0.05",route="/orders"}
http_request_duration_seconds_bucket{le="0.10",route="/orders"}
...
http_request_duration_seconds_bucket{le="+Inf",route="/orders"}
http_request_duration_seconds_sum{route="/orders"}
http_request_duration_seconds_count{route="/orders"}
~~~

Nếu cấu hình có **10 bucket boundaries được xuất** (bao gồm `+Inf` theo ví dụ), một tổ hợp labels có thể sinh **10 series `_bucket` + 1 `_sum` + 1 `_count` = 12 series**. Với 2.000 tổ hợp labels, riêng histogram này có thể có khoảng **24.000 series**.

Lưu ý **Prometheus native histograms** có cách biểu diễn samples khác classic histograms, không thể mặc định áp hệ số 12 trên native histograms. Cần xác minh client library, native histogram support, backend storage/remote-write compatibility và chi phí thực khi thay định dạng.

### 2.7. Labels Kubernetes dễ biến động

Những labels/attributes có thể nguy hiểm nếu dùng không chọn lọc:

| Nhãn | Vì sao rủi ro | Phương án |
| --- | --- | --- |
| `pod_uid` | Mỗi Pod replacement tạo UID mới | Dùng workload/service để aggregate; giữ UID ở logs/traces khi cần |
| `pod_name` | Pod names của Deployment/Job thay đổi liên tục | Xem nhu cầu node/Pod diagnostics; không dùng cho mọi SLO metric |
| `container_id` | Restart tạo ID mới | Dành cho debugging có retention ngắn |
| `user_id`/`customer_id` | Tập giá trị khổng lồ, PII | Không dùng metric label; log/trace với security controls |
| `request_id`/`trace_id` | Gần như unique mỗi request | Exemplars/logs/traces thay vì label |
| `raw_url`/`path` | ID/query string tạo vô hạn giá trị | Dùng route template `/orders/{id}` |
| `exception_message` | Chuỗi tự do, biến động | Dùng error code/class hữu hạn |
| `git_sha`/`image_digest` | Churn mỗi deploy | Chỉ metric metadata có chủ đích, aggregate vào dashboard |
| `namespace`/`service` | Thường cần thiết, nhưng tăng theo số tenants | Giữ có ngân sách, owner và naming chuẩn |

**Không xóa mọi nhãn Kubernetes theo phản xạ.** Một số metric cần `pod`, `node` hoặc `container` để chẩn đoán CPU, memory, OOM và scheduling. Điều đúng là **quy định tập labels theo từng loại metric và thời hạn giữ phù hợp**.

## 3. Những nguồn cardinality đặc thù trong Kubernetes

### 3.1. Workload biến động theo scheduler và controllers

Kubernetes thường thay thế Pods khi:

- Deployment tạo ReplicaSet/Pods mới trong rolling update.
- HPA tăng/giảm replicas.
- Pod bị OOMKilled, evicted, node mất kết nối.
- DaemonSet xuất hiện Pods trên nodes mới.
- Job/CronJob tạo Pods chạy một lần.
- StatefulSet thay Pod giữ tên logic ổn định nhưng UID thay đổi.

Nếu mỗi metric đều đính `pod_uid` hoặc `container_id`, series mới xuất hiện qua từng vòng đời. Kết quả:

~~~text
Số Pods đồng thời:        200
Pod creations mỗi ngày:   2.000
Các metric/Pod:           500

Active series sơ bộ:      200 × 500 = 100.000
Series identity mới/ngày: 2.000 × 500 = 1.000.000
~~~

Phép tính minh họa giả định mỗi Pod tạo 500 series riêng và không có trùng lắp. **Series churn** có thể rất lớn dù số Pods đồng thời chỉ 200. Cần phân biệt metrics **ở cấp container/Pod để debug** với metrics **tổng hợp cấp workload/service dùng cho SLO**.

### 3.2. `kube-state-metrics` không đo CPU runtime

`kube-state-metrics` (KSM) xuất các metrics về **trạng thái Kubernetes objects**, ví dụ tình trạng Deployment, số replicas, resource requests hoặc labels theo cấu hình. Nó khác metrics runtime từ kubelet/cAdvisor hay node exporter.

Một số tùy chọn cho phép bổ sung labels/annotations từ Kubernetes objects vào metrics KSM. Nếu cho phép mọi annotation, những giá trị mang:

- Commit hash/image digest thay liên tục.
- Owner free text, ticket IDs.
- Labels tùy ý của Jobs tạm thời.
- Thông tin nhạy cảm/PII ghi nhầm trong annotations.

thì cardinality và rủi ro lộ metadata có thể tăng mạnh. **Chỉ allowlist Kubernetes labels/annotations cần thiết**; tên flags/config cụ thể phụ thuộc phiên bản KSM.

### 3.3. Phân biệt target labels với application labels

Một scrape target có thể được Prometheus gắn:

~~~text
job="orders-api"
instance="10.1.2.3:8080"
namespace="orders"
pod="orders-api-7bb6..."
node="worker-2"
cluster="staging"
~~~

Application lại xuất:

~~~text
http_requests_total{route="/orders/{id}",method="GET",status="200"}
~~~

Khi kết hợp, **mỗi replica/target** có thể nhân các tổ hợp application labels. Nếu một metric đã có 120 series/target và có 50 targets, số series quan sát có thể gần `120×50=6.000`, chưa tính labels khác.

Vì thế việc “metric chỉ có ba labels” chưa chứng minh cardinality nhỏ; **job/instance/pod/cluster** từ discovery cũng đóng góp vào định danh series.

### 3.4. Container metrics cần giữ độ chi tiết thích hợp

Những metrics như CPU/container memory/working set, OOM/restarts, node pressure cần granular identifiers để chỉ đúng nơi lỗi. Có hai tầng hữu ích:

1. **Raw diagnostics ngắn hạn:** labels Pod/container/node đủ để tìm nguyên nhân sự cố.
2. **Recording rules/rollups dài hạn:** aggregate theo namespace, workload, service, node pool hoặc cluster để theo dõi xu hướng/SLO.

Nếu xóa `container` khỏi mọi metric CPU sẽ khó xác định container sidecar nào tăng tải. Nếu giữ `container_id` nhiều tháng trong mọi metric lại đắt mà ít giá trị sau khi Pod bị xóa.

### 3.5. Cardinality của HTTP metrics

Không nên:

~~~text
http_requests_total{
  path="/users/123/orders/987?token=abc",
  request_id="req-001",
  user_id="123"
}
~~~

Nên:

~~~text
http_requests_total{
  route="/users/{userId}/orders/{orderId}",
  method="GET",
  status_class="2xx"
}
~~~

Đây là **đổi thiết kế nhãn tại instrumentation**, không phải chỉ bỏ labels sau khi data đã phát ra. Không đưa API tokens/query strings vào metrics, vì metric labels có thể xuất hiện trong metadata APIs, query results, dashboards, alerts và logs.

### 3.6. Metrics cho SLO phải ổn định qua Pod replacement

Đo request error ratio:

~~~promql
sum(rate(http_requests_total{service="checkout",status_class="5xx"}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Công thức giả định ứng dụng xuất metric và `status_class` có giá trị `5xx`. Nó cho tỷ lệ lỗi theo traffic được instrument, cần xử lý **mẫu số bằng 0** và các endpoint health/probes nếu muốn SLO chính xác.

Điểm chính: metric cấp **service** nên vẫn có giá trị khi Pod được thay. Muốn drill down theo Pod thì xem metric cấp Pod/ngắn hạn cùng logs/traces, không bắt mọi alert SLO mang `pod_uid`.

## 4. Quy ước thiết kế labels và ngân sách từ lúc instrument

### 4.1. Chọn labels bằng câu hỏi vận hành

Trước khi thêm label, trả lời:

1. Có cần group/filter theo chiều này trong alert hoặc dashboard không?
2. Tổng số giá trị có **chặn trên hợp lý** không?
3. Giá trị có thay đổi mỗi request/deploy/restart không?
4. Có tạo dữ liệu cá nhân/bí mật không?
5. Nếu bỏ label, có nguồn khác (logs/traces) giúp điều tra chi tiết không?
6. Khi replica/namespace/cluster nhân lên, số series tối đa dự kiến là bao nhiêu?

Ví dụ dimension budget của HTTP metrics:

| Label | Giá trị ví dụ | Hạn mức thiết kế | Ghi chú |
| --- | --- | --- | --- |
| `service` | `checkout` | Theo service catalog | Bắt buộc có owner |
| `route` | `/orders/{id}` | Tập route template được review | Cấm raw URL với query params |
| `method` | GET/POST/PUT/DELETE | Nhỏ và hữu hạn | Nhất quán uppercase |
| `status_class` | 2xx/3xx/4xx/5xx | Nhỏ và hữu hạn | Có thể cần status code cụ thể cho endpoint |
| `cluster` | `staging-a` | Tập clusters quản lý | Không tự do tạo tên |
| `request_id` | Unique | **Không đưa vào metric label** | Dùng trace/log |

**Ngân sách là quy ước có owner**, không chỉ ghi số trên dashboard; CI, instrumentation tests và ingestion limits cần hỗ trợ thực thi.

### 4.2. Labels càng nhiều càng không chắc hữu ích

Metric có sáu labels mỗi label hai giá trị có trần 64 tổ hợp. Một label thứ bảy có 1.000 giá trị khiến trần tăng tới 64.000. Thêm dimension vì “có thể cần sau này” là một quyết định chi phí lớn.

Đừng cực đoan cấm mọi label: bỏ `route` khỏi histogram latency có thể làm mất khả năng phân biệt endpoint checkout chậm với endpoint static khỏe. Chọn **độ phân giải thấp nhất vẫn trả lời được câu hỏi vận hành**.

### 4.3. Tránh nhãn nhận dữ liệu do người dùng tự nhập

Các trường không nên làm label metrics:

- Tên tìm kiếm, email, số điện thoại, IP đầy đủ khi không thật sự cần.
- `user_id`, `tenant_user_id` có hàng triệu giá trị.
- URL raw chứa orderId, UUID, query string.
- SQL statement raw, exception message raw, stack trace.
- Mọi giá trị bất kỳ từ request headers.

Nếu nghiệp vụ cần phân tích theo khách hàng, thiết kế **analytics pipeline hoặc logs/traces với quyền hạn/truy vấn/retention phù hợp**. Không ép Prometheus làm kho dữ liệu per-customer transaction.

### 4.4. Cẩn thận với metric labels “bị mất”

Khi xóa một label tại collector, hai series khác nhau có thể **trở thành cùng một label set**. Ví dụ:

~~~text
requests_total{route="/orders",user_id="A"} 10
requests_total{route="/orders",user_id="B"} 20

Sau khi bỏ user_id:
requests_total{route="/orders"} 10
requests_total{route="/orders"} 20
~~~

Đây không phải phép cộng đúng bằng 30 một cách tự động. Với counters, hai series có thể tạo duplicate/out-of-order samples hoặc giá trị nhảy sai. **Cách ưu tiên là sửa instrumentation để không bao giờ tạo label `user_id`**, hoặc dùng pipeline **aggregation đúng ngữ nghĩa** ở lớp hỗ trợ trước khi đẩy vào backend.

Nếu đã ingest nhiều series, recording rule có thể aggregate đúng theo labels:

~~~promql
sum without (user_id) (rate(requests_total[5m]))
~~~

Nhưng recording rule **không tự loại raw series khỏi TSDB**; muốn giảm ingestion/retention phải có chính sách lưu và drop/transform khác, có kiểm thử không làm sai counter semantics.

### 4.5. Exemplars liên kết metric với trace

Một số hệ thống có thể gắn **exemplars** để liên kết một observation của histogram/counter với trace ID, mà không tạo label `trace_id` cho **mỗi metric time series**. Khi hỗ trợ:

~~~text
Latency p99 tăng
  → metric histogram query
  → exemplar trace ID
  → mở trace cụ thể để chẩn đoán
~~~

Việc này phụ thuộc exporter, Prometheus/OpenTelemetry versions, TSDB/backend và Grafana integration. **Không mặc định có exemplars ở mọi môi trường**; và exemplar có thể chứa nhận dạng, cần kiểm soát telemetry data access.

### 4.6. Metric names và thay đổi tương thích

Đổi từ `http_requests_total` sang `http_server_requests_total` có thể làm dashboard/alerts không còn data. Quy trình:

1. Lập inventory dashboard/recording rules/alerts dùng metric cũ.
2. Thiết kế metric mới với labels/counters/histograms chính xác.
3. Có thời gian chuyển tiếp hoặc dual emission **có giới hạn thời gian** nếu khả năng chịu tải cho phép.
4. Update queries/alerts và xác minh không có data gaps.
5. Gỡ metric cũ theo release, theo dõi series/samples giảm.

Dual emission vô thời hạn **tăng gấp đôi chi phí** cho những metrics trùng; cần owner và hạn kết thúc migration.

## 5. Giới hạn cardinality trong Prometheus mà không làm hỏng tín hiệu

### 5.1. Thứ tự ưu tiên các điểm kiểm soát

~~~mermaid
flowchart LR
    SRC["App instrumentation / exporters"] --> SCR["Scrape target discovery"]
    SCR --> ING["Prometheus ingest + local TSDB"]
    ING --> REM["Remote write"]
    REM --> BACK["Remote backend"]
    ING --> QUERY["Recording rules / PromQL"]
    BACK --> QUERY
~~~

Mức ưu tiên thường là:

1. **Sửa instrumentation/exporter**: không tạo series vô hạn từ đầu.
2. **Chọn target/metrics cần scrape**: chỉ metrics có giá trị vận hành.
3. **Lọc/chuyển tại scrape**: giảm ingest trước local TSDB khi có cơ chế an toàn.
4. **Giới hạn remote-write**: tránh chuyển dữ liệu không cần sang backend đắt tiền.
5. **Recording rules/rollups**: tạo tín hiệu tổng hợp nhanh cho queries/retention.
6. **Retention/query budgets**: giới hạn chi phí dữ liệu đã đến backend.

Không chỉ đặt query limit để “chữa” series bùng nổ: query limit có thể bảo vệ dashboard, nhưng **ingest/WAL/index vẫn đang chịu tải**.

### 5.2. `relabel_configs` khác `metric_relabel_configs`

Trong Prometheus scrape configuration:

- `relabel_configs` thường xử lý **target metadata trước scrape**: chọn target, gắn/đổi labels của target.
- `metric_relabel_configs` xử lý **samples sau scrape trước ingest**: có thể drop hoặc chỉnh series, nhưng không hoàn tác chi phí exporter đã tạo dữ liệu hay HTTP scrape response đã được tải.
- `write_relabel_configs` trong remote-write xử lý samples **trên đường gửi remote**, không giảm dữ liệu đã ingest vào local Prometheus TSDB.

**Không nhầm ba thời điểm này** khi đo saving: remote-write drop có thể giảm bill backend đích nhưng không giảm RAM local head block tương ứng.

### 5.3. Ví dụ cấu hình drop một metric debug tại scrape

Ví dụ **trích đoạn cấu hình Prometheus**, không phải Kubernetes manifest hoàn chỉnh:

~~~yaml
scrape_configs:
  - job_name: app-demo
    scrape_interval: 30s
    static_configs:
      - targets:
          - app-metrics.monitoring.svc:8080
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_request_per_user_total'
        action: drop
~~~

Nếu metric `debug_request_per_user_total` không phục vụ cảnh báo và có label user ID rất lớn, drop ở scrape có thể giảm local TSDB ingest. Tuy nhiên:

- **Phải xác minh không có alert/dashboard/recording rule cần metric đó.**
- Regex `regex` phải match đúng tên cần drop; không dùng `.*` bừa bãi.
- Dữ liệu đã tồn tại vẫn ở TSDB cho tới khi retention/delete vận hành xử lý; drop không xóa lịch sử ngay.
- Collector/app vẫn có chi phí tạo/export metric.
- Cú pháp/topology phụ thuộc Prometheus operator/Helm CRD; `ServiceMonitor` có fields riêng, không copy trích đoạn này thành một Kubernetes object.

### 5.4. Vì sao `labeldrop` là con dao hai lưỡi?

Một rule:

~~~yaml
metric_relabel_configs:
  - regex: 'request_id'
    action: labeldrop
~~~

có thể làm các series từng khác `request_id` **đụng nhãn** và khiến ingestion/counter không đúng. Không áp dụng vào production với hy vọng mọi số đếm tự được gộp. Nếu cần giảm cardinality:

- Ưu tiên xóa `request_id` ngay tại nguồn instrument.
- Hoặc drop **toàn bộ metric sai thiết kế** và thay bằng metric tổng hợp đúng.
- Nếu cần tổng hợp, dùng exporter/collector aggregation có semantics được chứng minh.
- Có regression tests kiểm tra metric cardinality, counter monotonicity và alerts.

### 5.5. `sample_limit` và giới hạn labels

Prometheus hỗ trợ một số giới hạn scrape như `sample_limit`, `label_limit`, `label_name_length_limit`, `label_value_length_limit` theo phiên bản. Chúng có thể bảo vệ hệ thống trước target xuất quá nhiều samples/labels.

Nhưng đây là **cầu chì**, không phải chính sách tự động tổng hợp hợp lệ. Khi vượt giới hạn, **cả scrape có thể thất bại** theo semantics cấu hình, gây mất tín hiệu tốt cùng metric gây lỗi. Ví dụ trích đoạn:

~~~yaml
scrape_configs:
  - job_name: app-demo
    scrape_interval: 30s
    sample_limit: 10000
    label_limit: 40
    static_configs:
      - targets:
          - app-metrics.monitoring.svc:8080
~~~

Con số chỉ minh họa cho **target đã sizing**; không áp bừa cho node exporter/KSM/Prometheus vì targets khác có mức sample rất khác. Phải monitor `up`, scrape failures, samples-scraped và error logs, thử trong sandbox trước khi bật ở production.

### 5.6. `write_relabel_configs` và remote backend

Ví dụ chỉ muốn gửi một phần metrics về long-term backend:

~~~yaml
remote_write:
  - url: https://example.invalid/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_request_per_user_total'
        action: drop
~~~

Đây là **ví dụ khái niệm**, URL không tồn tại, không chứa credential và không apply. Cách làm có thể giảm dữ liệu gửi remote, nhưng metrics vẫn có trong local TSDB (trừ khi cũng lọc ở scrape). Nếu chuyển lưu trữ dài hạn sang remote, phải xác nhận dashboards/alerts chạy ở nguồn nào trước khi drop.

### 5.7. Recording rules không phải retention tự động

~~~yaml
# Ví dụ rule file của Prometheus; không phải Kubernetes resource đầy đủ.
groups:
  - name: checkout-rollups
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, route, method) (
            rate(http_requests_total{service="checkout"}[5m])
          )
~~~

Rule tạo **series tổng hợp mới** để query nhanh hoặc dùng cho long-term reporting. Raw series vẫn tồn tại nếu scrape/retention không đổi; do đó ghi rule có thể **tăng active series ban đầu** một chút. Savings đến khi bạn thiết kế đường raw vs rollup retention/remote-write chính xác, không phải nhờ câu lệnh `record` tự xóa dữ liệu gốc.

### 5.8. Query tìm cardinality trong sandbox

Trong Prometheus có dữ liệu nhỏ và job xác định, có thể chạy:

~~~promql
# Đếm series đang có mặt trong instant vector theo phạm vi job.
count({job="app-demo",__name__=~".+"})
~~~

~~~promql
# Top tên metric theo số series trong job nhỏ.
topk(10, count by (__name__) ({job="app-demo",__name__=~".+"}))
~~~

~~~promql
# Số series theo route nếu metric này tồn tại.
count by (route) (http_requests_total{job="app-demo"})
~~~

Các query là ví dụ, cần bỏ dấu comment khi dùng trong UI/API tương ứng và thay job theo môi trường. **Không chạy truy vấn quét mọi series trên hệ Prometheus production lớn mà không giới hạn job/tenant/time**, vì chính cardinality exploration có thể tạo query load và OOM. Với hệ lớn, ưu tiên công cụ/cardinality dashboards của TSDB/backend có owner và giới hạn.

### 5.9. Đếm hiện tại không cho biết series churn trong 30 ngày

Instant vector chỉ phản ánh những series có sample đủ gần theo PromQL lookback/semantics hiện tại. Nó không đếm **mọi labelset từng có trong retention**. Muốn điều tra churn, có thể dùng ingestion/TSDB head series created/removed metrics theo Prometheus version, backend cardinality reports và metadata/TSDB status tools trong phạm vi được phép.

Đừng chạy `promtool tsdb analyze` trực tiếp trên dữ liệu production đang được phục vụ mà không có runbook/platform approval, vì nó truy cập blocks và có overhead; dùng snapshot/copy an toàn nếu cần phân tích offline.

## 6. OpenTelemetry Collector: giới hạn, biến đổi và bảo vệ pipeline

### 6.1. Collector không phải chỗ “vứt mọi thứ vào”

OpenTelemetry Collector (OTel Collector) thường có:

~~~text
Receivers → Processors → Exporters
                  ↓
       memory/batch/filter/sampling
~~~

Một cấu hình có thể thu OTLP từ services, enrich Kubernetes metadata, lọc attributes, batch và gửi sang các metrics/logs/traces backends. Tuy nhiên chi phí xuất hiện tại **nhiều bước**:

- SDK đã tạo data/labels/spans.
- Receiver đã nhận payload qua network.
- Processor parse, map và buffer.
- Exporter nén và gửi remote; retries có thể tạo queue lớn.
- Backend ingest/index/storage/query.

Lọc ở Collector **không hoàn tác hoàn toàn chi phí instrumentation hay network từ SDK tới Collector**. Với label/attribute vô hạn, giảm từ nguồn luôn đáng ưu tiên.

### 6.2. Resource attributes và telemetry attributes có thể bị lạm dụng

Một OTel resource có thể mang:

~~~text
service.name = checkout
k8s.namespace.name = orders
k8s.pod.name = orders-api-123
k8s.pod.uid = <unique-uid>
deployment.environment.name = staging
~~~

Nếu tất cả attributes được tự động chuyển thành **Prometheus labels trên mọi metric**, những attributes có cardinality cao sẽ tăng số series. Cần quy định ánh xạ metadata:

| Attribute | Metrics | Logs | Traces |
| --- | --- | --- | --- |
| `service.name` | Giữ | Giữ | Giữ |
| `k8s.namespace.name` | Giữ nếu phân tách tenants | Giữ | Giữ |
| `k8s.pod.name` | Chọn lọc theo metric | Thường hữu ích | Hữu ích khi chẩn đoán |
| `k8s.pod.uid` | Tránh cho mọi service metrics | Có thể giữ thời hạn ngắn | Khi cần correlation |
| `enduser.id` | Không tự đổi thành metric label | Chỉ khi có cơ sở pháp lý/PII policy | Chỉ khi cần và có bảo vệ |
| `request_id` | Không tạo metric series | Có thể xuất trong structured log | Dùng trace context |

Semantic conventions của OpenTelemetry có thể đổi tên/phiên bản; khi nâng SDK/Collector, xác minh thuộc tính thực đang xuất. Đừng dựa vào một bảng cũ để kỳ vọng schema của mọi exporter giống hệt.

### 6.3. Memory limiter và batch giúp ổn định, không thay cardinality governance

Một pipeline OTel Collector thường cân nhắc:

- **Memory limiter:** giảm nguy cơ Collector OOM khi data influx tăng; có thể trả lỗi/drop tùy signal/pipeline behavior.
- **Batch:** giảm overhead request tới backend, tận dụng nén/throughput.
- **Queue/retry:** xử lý backend tạm không sẵn sàng, cần max queue và retry budget.
- **Filter/transform:** loại dữ liệu ít giá trị hoặc dữ liệu nhạy cảm theo rule.
- **Sampling:** giảm số traces xuất đi, chọn theo quyết định giữ/bỏ.
- **Kubernetes metadata enrichment:** hữu ích cho truy vấn, nhưng phải allowlist những attributes làm labels.

Không xem `memory_limiter` như hard quota số series hay ngân sách tenant. Nếu nó bảo vệ bằng cách từ chối dữ liệu, **phải alert dropped/refused telemetry**, nhất là tín hiệu cần cho incident response.

### 6.4. Ví dụ khái niệm pipeline và vị trí giới hạn

~~~yaml
# MẪU KIẾN TRÚC, không phải cấu hình Collector đủ để chạy.
# Receiver/exporter, credentials, TLS và processor schema phải
# được xác minh với Collector distribution/version cụ thể.
receivers:
  otlp:
    protocols:
      grpc: {}
      http: {}
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
    spike_limit_mib: 128
  batch:
    timeout: 5s
    send_batch_size: 512
exporters:
  # Cấu hình exporter đích sẽ do platform owner xác nhận.
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: []
~~~

**Trích đoạn trên chưa có exporter hợp lệ** và không được apply. Nó chỉ minh họa thứ tự processor thường dùng; các distributions/versions có thể yêu cầu schema khác và exporter cụ thể. Không bỏ telemetry vì cấu hình `exporters: []` trong production.

### 6.5. Lọc logs/traces theo giá trị, không chỉ theo chi phí

Thứ tự ra quyết định:

1. **Cấm từ nguồn**: passwords, bearer tokens, thẻ thanh toán, full PII trong mọi signal.
2. **Giữ bắt buộc**: error/critical audit events và tín hiệu SLO được phê duyệt.
3. **Giảm độ chi tiết**: logs DEBUG lặp, traces success bình thường, attributes dư.
4. **Aggregate/summarize**: counters/histograms, exemplars, recordings.
5. **Retain theo tier**: chi tiết ngắn hạn, aggregate dài hạn, security audit theo quy định.

Lọc thô mọi logs chứa từ `error` có thể làm mất thông tin điều tra; mọi loại telemetry cần owner định nghĩa “critical evidence” trước khi triển khai drop rules.

### 6.6. Trách nhiệm khi backend không nhận dữ liệu

Khi backend trả 429/503, Collector có thể buffer và retry, làm:

~~~text
Backend overloaded
  → exporter retry queue dài
  → Collector memory/disk queue tăng
  → receiver từ app bắt đầu bị backpressure
  → app SDK có thể drop/spool telemetry
  → quan sát sự cố chính lại bị mất dữ liệu
~~~

Tạo giám sát độc lập cho chính Collector: queue occupancy, rejected items, send failures, dropped data, export latency, CPU/memory, disk buffers. Đừng thu toàn bộ internal Collector metrics với nhãn per-item vô hạn.

### 6.7. Giới hạn multi-tenant phải nằm ở chỗ tin cậy

Nếu Collector dùng chung nhiều namespaces, đừng tin `tenant_id` field do app có quyền tự đặt để quyết định ngân sách. Có thể dùng identity từ mTLS/verified tokens, Kubernetes metadata từ nguồn được kiểm soát, hoặc endpoint/Collector riêng theo tenant. Bảo vệ:

- Ai được gửi vào receiver?
- Ai được gắn/tạo resource attributes?
- Ai được sửa pipeline/filters/exporter configuration?
- Ai được đọc logs/traces của tenant khác?
- Ai bị chargeback cho dữ liệu đã ingest?

**Một label giả mạo có thể vừa chuyển chi phí sang nhóm khác vừa làm lộ dữ liệu qua phân vùng backend sai.**

## 7. Logs: giới hạn byte, cardinality nhãn và retention

### 7.1. Logs và metrics có khái niệm cardinality khác nhau

Với logs, cần phân biệt:

- **Tốc độ logs:** số records/s, bytes/s.
- **Kích thước từng record:** stack trace, JSON payload, request body.
- **Index labels/facets:** trường nào được index để filter nhanh.
- **Stream cardinality:** ví dụ trong Loki, tập giá trị của labels tạo ra nhiều log streams.
- **Full-text/query cost:** số shards/chunks/bytes phải scan khi tìm kiếm.
- **Retention:** giữ records trong bao lâu; index/chunks có lifecycle riêng.

Đừng đồng nhất “100.000 dòng log” với “100.000 Prometheus series”. Logs thường tính phí/độ nặng theo **bytes và indexing**, nhưng hệ như Loki cũng rất nhạy với số lượng streams do labels.

### 7.2. Không đưa request ID vào log stream labels

Ví dụ structured log:

~~~json
{
  "timestamp": "2026-11-29T09:00:00Z",
  "level": "ERROR",
  "service": "checkout",
  "namespace": "orders",
  "route": "/orders/{id}",
  "trace_id": "demo-trace-id",
  "request_id": "demo-request-id",
  "message": "database connection timeout"
}
~~~

Trong log backend kiểu Loki:

- Labels/indexed streams có thể giữ `service`, `namespace`, `level` nếu phù hợp.
- `request_id`/`trace_id` có thể nằm trong **log body/structured metadata** hỗ trợ truy vấn, không nên làm stream labels gây high cardinality.
- Các trường PII phải được redacted/truncated theo policy trước khi lưu.

Khả năng structured metadata, indexing/search và query syntax khác nhau theo backend/version; không tự áp mọi quy tắc của Loki cho Elasticsearch hoặc SaaS.

### 7.3. Tính bytes logs theo tốc độ

Giả sử 300 Pods, mỗi Pod ghi trung bình 200 dòng/phút, mỗi dòng trung bình 500 bytes (trước nén):

\[
300\times200\times500=30{,}000{,}000\text{ bytes/phút}.
\]

Trong một ngày:

\[
30{,}000{,}000\times1{,}440
=43{,}200{,}000{,}000\text{ bytes/ngày}
\approx43.2\text{ GB/ngày}.
\]

Nếu retention 30 ngày ở tốc độ không đổi, lượng **raw log bytes** ước tính là `43.2×30=1,296 GB ≈1.30 TB` (theo GB thập phân). Đây **không phải dung lượng hóa đơn chắc chắn**: nén, index, replication, backlog, metadata và pricing tiers có thể làm khác nhiều.

### 7.4. DEBUG logs dễ tạo chi phí theo cấp số nhân

Đổi log level từ WARN sang DEBUG có thể tăng:

- Records/s và average record size.
- Network egress và CPU parse.
- Số truy vấn cảnh báo false positives nếu query không filter.
- Index fields/cardinality.
- Khả năng lộ PII/tokens trong request bodies.

Ưu tiên bật DEBUG **cho một service/replica hoặc một cửa sổ ngắn có TTL**, ghi change owner và sau đó tự hạ level. Không bật toàn cluster khi chưa có capacity và security approval.

### 7.5. Giới hạn log source và backend

Các lớp:

| Điểm | Có thể làm | Giới hạn |
| --- | --- | --- |
| Application | Log level, sampling, cấu trúc fields, truncation | Cần sửa code/config và kiểm thử |
| Container runtime/kubelet | Log rotation/max files | Giảm disk retention, **không trực tiếp cap tốc độ ghi** |
| Log collector | Filter, redact, batch, drop debug | Có thể làm mất dữ liệu quan trọng |
| Ingestion gateway | Per-tenant bytes/s, burst/429 | Backpressure có thể làm local buffers đầy |
| Backend | Retention/index/query quotas | Ingest đã đến có thể vẫn phát sinh chi phí |
| Object storage | Lifecycle/retention tiers | Chưa chắc điều chỉnh index và data linked |

Giới hạn nên được đo bằng **bytes accepted, bytes dropped, queue lag và thời gian tìm được log cần thiết**, không chỉ giảm chi phí trên bảng giá.

### 7.6. Kubernetes Events không phải kho log lâu dài

Kubernetes Events hỗ trợ các trạng thái như `FailedScheduling`, `BackOff`, `FailedMount`. Chúng thường có **vòng đời/TTL ngắn và có thể gộp/rotate** tùy API server/controller. Không dựa hoàn toàn vào `kubectl get events` sau nhiều ngày để điều tra sự cố cũ.

Nếu muốn lưu Events lâu hơn, cần thu vào log/event backend với retention và quyền truy cập được quản lý. Nhưng **không dùng Events thay cho Kubernetes API audit logs**: audit ghi request/actor/API decision theo audit policy, còn Events là thông báo trạng thái từ components.

### 7.7. Chọn retention logs theo use case

Ví dụ policy thiết kế (không phải mặc định):

| Loại logs | Truy cập chính | Retention giả định | Lý do |
| --- | --- | --- | --- |
| Application DEBUG | Ngắn hạn, troubleshooting | 1–3 ngày | Đắt, dễ chứa dữ liệu chi tiết |
| Application INFO/WARN | Điều tra vận hành | 7–14 ngày | Cần nối timeline sự cố |
| Application ERROR | Incident response và trends | 14–30 ngày | Giữ lỗi đủ lâu, có thể tổng hợp |
| Infrastructure/platform logs | Sự cố cluster/node | 14–30 ngày | Đối chiếu rollout, node events |
| Security audit | Tuân thủ/pháp lý/incident | Theo policy tổ chức, có thể dài hơn | Integrity, phân quyền và legal hold |

**Các mốc trên chỉ minh họa**. Không tự giảm security audit xuống 3 ngày hoặc giữ PII vô thời hạn. Chính sách thực phải căn cứ yêu cầu pháp lý/hợp đồng, data classification, incident investigation window và nơi lưu trữ.

### 7.8. Dữ liệu nhạy cảm và logs retention

Retention dài có thể làm tăng:

- Thời gian tồn tại credential đã lộ.
- Khối lượng PII phải quản lý theo chính sách bảo vệ dữ liệu.
- Bề mặt tìm kiếm/exfiltration qua quyền query logs.
- Phí backup/replication/egress.

Nên:

- Không ghi Secret values/token/password từ nguồn.
- Redact/mask ở collector như lớp bổ sung, có kiểm thử regex/structured fields.
- Mã hóa at rest/in transit theo platform.
- Per-tenant RBAC cho log backend.
- TTL/lifecycle và quy trình legal hold/delete được kiểm chứng.
- Audit quyền query/export logs; không cho mọi developer xem mọi namespace.

## 8. Traces: sampling có chủ đích, không làm mất giao dịch cần điều tra

### 8.1. Một request có thể tạo nhiều spans

Một request HTTP đi qua:

~~~text
Ingress → frontend → orders-api → payment-api → database → message queue
           1 span      3 spans      2 spans       2 spans     2 spans
~~~

Giả sử hệ thống nhận 500 requests/s, mỗi trace trung bình 10 spans, mỗi span sau serialization khoảng 1 KB (ví dụ raw, chưa nén):

\[
500\times10\times1{,}000=5{,}000{,}000\text{ bytes/s}.
\]

Trong một ngày:

\[
5{,}000{,}000\times86{,}400=432\text{ GB/ngày}
\]

trước nén, sampling, indexing và replication. Đây chỉ là **ước tính để sizing**, thực tế span sizes, attributes, errors và trace counts thay đổi.

### 8.2. Head-based sampling

**Head sampling** quyết định giữ/bỏ trace rất sớm, thường tại SDK dựa tỷ lệ xác suất/trace context:

~~~text
1000 requests
  → sample 10%
  → khoảng 100 traces được xuất (trung bình)
~~~

Ưu điểm:

- Giảm load SDK→Collector và downstream từ sớm.
- Ít memory/queue hơn ở sampling infrastructure.
- Dễ dự tính ngân sách trung bình.

Giới hạn:

- Có thể bỏ đúng request hiếm gây lỗi/latency cao.
- Nếu propagation/sampling giữa services không nhất quán, trace bị thiếu spans.
- Tỷ lệ 10% không bảo đảm 10% **mỗi endpoint, mỗi phút hoặc mỗi error class** trong một mẫu nhỏ.

Head sampling thích hợp để giảm footprint phổ quát khi cần, nhưng không đủ một mình cho điều tra lỗi hiếm quan trọng.

### 8.3. Tail-based sampling

**Tail sampling** đưa quyết định sau khi quan sát thêm spans của trace. Có thể ưu tiên:

- Traces có status ERROR.
- Traces latency vượt ngưỡng (cần biết request duration).
- Các dịch vụ/route critical.
- Một tỷ lệ nhỏ success traces làm baseline.

Ưu điểm: giữ nhiều trace có giá trị khi sự cố. Giới hạn:

- Collector/processor thường **phải nhận và buffer spans trước khi quyết định**, nên không làm giảm toàn bộ chi phí network/ingest đầu nguồn.
- Cần `decision_wait`, capacity memory/trace cache và xử lý traces đến trễ.
- Trong hệ phân tán, spans của cùng trace cần được route tới **cùng thành phần đưa quyết định** hoặc dùng kiến trúc hỗ trợ; load balancing sai có thể tạo traces thiếu.
- Giữ tất cả errors trong sự cố lớn có thể vẫn bùng nổ; cần budgets và backpressure.

**Tail sampling không phải đồng nghĩa “giảm mọi chi phí xuống đúng sampling rate”.** Nó chủ yếu giảm lượng data downstream sau điểm quyết định.

### 8.4. Ví dụ chính sách giữ traces

~~~text
checkout production:
  100% traces cho giao dịch bị error (nếu ngân sách cho phép)
  100% traces latency vượt ngưỡng severe
  5–10% success traces ở route trọng yếu
  tỷ lệ thấp hơn cho health check/static endpoints
  max ingest bytes/s, queue limits và alert nếu sampling thay đổi
~~~

Đây là **policy ý tưởng**, không phải cấu hình triển khai cụ thể. Nếu error storm xảy ra, 100% error traces có thể gây backend saturation; policy cần có **hard budgets hoặc adaptive sampling** được test để không làm mất toàn bộ observability.

### 8.5. Traces sampling khác metrics SLO

Không nên dùng traces sample rate thấp để tính chính xác **toàn bộ requests và error rate** nếu không có weighting/methodology đúng. Thông thường:

- Metrics counters/histograms đầy đủ, labels bounded → alert/SLO chính.
- Traces sampled → điều tra request path và bottleneck.
- Logs structured → chi tiết lỗi và correlation.

Nếu sampling làm mất traces của nhóm lỗi rất hiếm, cần tăng sampling có điều kiện hoặc thêm điều kiện trên spans/errors. Nhưng vẫn giữ **metrics đáng tin và đủ coverage** cho paging.

### 8.6. Tracing attributes cũng có chi phí và rủi ro

Một span chứa:

~~~text
http.route="/orders/{id}"
db.system="postgresql"
db.operation="SELECT"
service.name="orders-api"
~~~

thường hữu ích hơn việc ghi nguyên SQL có giá trị người dùng hoặc full HTTP request body. Những attributes như:

~~~text
http.target="/orders/123?card=..."
db.statement="SELECT ... WHERE email='...'"
enduser.email="person@example.com"
~~~

có thể lộ PII và tăng kích thước span, index/search cost. Không dựa vào “trace giữ 7 ngày” để cho phép ghi credentials: **phải loại từ nguồn và bảo vệ dữ liệu ở backend**.

### 8.7. Correlate giữa metrics/logs/traces

Pattern gợi ý:

~~~text
Alert p99 latency SLO từ metric histogram
  ↓
Grafana/dashboard nhìn service + route template
  ↓
Exemplar hoặc trace search lọc thời gian/service
  ↓
Span cho thấy DB pool wait 600ms
  ↓
Structured log có trace_id để tìm lỗi và request context đã redacted
~~~

Không cần metric label chứa mỗi `trace_id` để làm được điều này. Kết nối bằng tracing context và tool UI, đồng thời **quyền xem trace/log phải tuân thủ tenant boundary**.

## 9. Retention: dữ liệu nào cần giữ trong bao lâu?

### 9.1. Ba trục quyết định retention

Retention nên dựa trên:

1. **Mức chi tiết:** Pod-level raw metrics, workload rollups, per-request logs/traces.
2. **Giá trị theo thời gian:** troubleshooting phút/giờ gần đây, xu hướng capacity theo tuần/tháng, audit compliance theo kỳ bắt buộc.
3. **Phân loại dữ liệu:** PII/Secret, security records, dữ liệu cần legal hold, dữ liệu có yêu cầu xóa/giữ riêng.

Không mặc định “logs 30 ngày, metrics 30 ngày, traces 30 ngày” cho mọi dữ liệu. Một metric SLO aggregate có thể hữu ích trong 13 tháng để tính seasonality, còn Pod UID raw metric tồn tại 13 tháng thường tốn tiền mà ít giá trị.

### 9.2. Tầng dữ liệu nóng, ấm và dài hạn

~~~mermaid
flowchart TD
    RAW["Raw metrics/logs/traces độ phân giải cao"] --> HOT["Hot tier: điều tra gần đây"]
    RAW --> ROLL["Rollups / downsample / summaries"]
    ROLL --> WARM["Warm tier: xu hướng, capacity"]
    WARM --> LONG["Long-term: aggregates/compliance có chọn lọc"]
    HOT --> EXPIRE["TTL/retention deletion"]
    WARM --> EXPIRE
    LONG --> EXPIRE
~~~

**Downsampling** giảm số điểm dữ liệu nếu pipeline/backend hỗ trợ; **aggregation** có thể giảm số label dimensions. Hai kỹ thuật không tự giống nhau. Ví dụ giữ p99 tính trực tiếp trên p99 downsample sai phương pháp có thể gây kết luận sai; với histogram, nên roll up buckets/counts đúng ngữ nghĩa trước khi tính quantiles.

### 9.3. Bảng chính sách minh họa

| Dữ liệu | Hot | Aggregate/long term | Ý nghĩa |
| --- | --- | --- | --- |
| Pod/container raw CPU/mem | 7–15 ngày | Workload/node-pool aggregates 90–180 ngày | Debug Pod mới/mất, planning xu hướng |
| HTTP SLO counters/histograms | 15–30 ngày ở độ phân giải cao | Service/route rollups 6–13 tháng | Error budget, seasonality |
| DEBUG logs | 1–3 ngày | Thường không lưu lâu | Tốn dữ liệu/PII |
| INFO/ERROR logs | 7–30 ngày | Aggregated error counts dài hơn | Incident response |
| Success traces sampled | 3–7 ngày | Chỉ aggregate metrics lâu hơn | Điều tra latency patterns |
| Error/high-latency traces | 7–30 ngày | Có thể giữ metadata/tổng hợp riêng | Phân tích sự cố nghiêm trọng |
| Kubernetes Events | TTL ngắn theo cluster | Event collector có chọn lọc 7–30 ngày | Điều tra lifecycle |
| Audit/security records | Theo chính sách bắt buộc | Archive có integrity/legal hold | Điều tra và tuân thủ |

Các con số chỉ là **ví dụ thiết kế**, không phải Kubernetes/SaaS defaults hoặc khuyến nghị pháp lý. Owner cần kiểm tra RPO/RTO, audit requirements, data residency và nhu cầu investigations trước khi quyết định.

### 9.4. Retention local Prometheus và backend remote khác nhau

Prometheus local TSDB có thể cấu hình retention theo thời gian hoặc dung lượng, ví dụ flags phổ biến:

~~~text
--storage.tsdb.retention.time=15d
--storage.tsdb.retention.size=20GB
~~~

Đây là ví dụ, không phải hướng dẫn sửa Prometheus đang chạy. Cần kiểm tra phiên bản, deployment method (operator/Helm/Pod args) và disk capacity. Local retention:

- Không nhất thiết áp cho **remote backend** nhận `remote_write`.
- Không tự quyết định logs/traces retention.
- Không tạo long-term rollups nếu chưa có pipeline riêng.
- Có thể cần headroom cho WAL/compaction/temp files, không coi size retention là giới hạn disk sử dụng tức thời tuyệt đối.

Nếu vừa bật local retention 7 ngày vừa giữ remote metrics 12 tháng, **chi phí dài hạn vẫn tồn tại** ở remote backend.

### 9.5. Retention không đồng nghĩa deletion ngay tức khắc

Nhiều TSDB/log backends xóa data theo blocks/chunks/compaction/lifecycle jobs, nên khi đổi retention từ 30 xuống 7 ngày:

- Việc xóa vật lý có thể trễ.
- Bill có thể tiếp tục bao gồm data/chunks/replicas chờ lifecycle.
- Index/metadata có thể có vòng đời khác raw data.
- Backups/snapshots/legal hold có thể giữ bản sao.
- Một số backend có minimum retention/billing windows.

**Không hứa “đổi retention hôm nay thì ngày mai storage giảm đúng 77%”** nếu chưa hiểu kiến trúc backend và lịch cleanup.

### 9.6. Gắn retention với chất lượng truy vấn

Khi giảm raw metric resolution sau 7 ngày, một dashboard query `rate(...[1m])` cho khoảng 180 ngày có thể không còn phù hợp. Nên:

1. Có recording rules/rollup đúng ngữ nghĩa.
2. Thiết kế dashboards tự chọn resolution theo time range, nếu datasource hỗ trợ.
3. Tránh tính trung bình của các percentiles độc lập như giá trị p99 toàn hệ.
4. Kiểm thử dashboard/alert với dữ liệu ở cả hot và long-term tiers.
5. Ghi nhãn “ước tính/tổng hợp” khi độ phân giải không giống raw.

**Cắt dữ liệu không kèm cập nhật quy trình query** có thể tạo “dashboard vẫn hiện số nhưng số đó sai cách tính”.

### 9.7. Retention và audit evidence phải tách quyền quản trị

Application dev có thể được tự điều chỉnh mức DEBUG logs cho incident, nhưng không nên tự xóa audit records có retention bắt buộc. Tổ chức thường cần:

- Chính sách access theo group/tenant.
- Retention/immutable storage hoặc WORM khi có yêu cầu tuân thủ.
- Quy trình legal hold và xóa dữ liệu theo quy định.
- Audit logs ai đã query/export/delete data.
- Encryption/backup/data residency.
- Tách admin vận hành monitoring khỏi owner của security audit khi phù hợp.

Trong bài học thực hành, **không xóa dữ liệu telemetry production** để đo saving; chỉ lập tính toán hoặc sandbox fixtures.

## 10. Tính chi phí quan sát: ingest, lưu trữ, truy vấn, truyền dữ liệu

### 10.1. Phân rã tổng chi phí trước khi tối ưu

Một mô hình:

\[
C_{\text{total}}
=C_{\text{collect}}
+C_{\text{ingest}}
+C_{\text{storage}}
+C_{\text{query}}
+C_{\text{egress}}
+C_{\text{operations}}.
\]

Trong đó:

- `collect`: CPU/RAM/Pod/node/disk của agents, collectors, exporters và scrape.
- `ingest`: bytes/samples/series được backend nhận và index.
- `storage`: dung lượng retained, replication, blocks/chunks/index.
- `query`: CPU/memory/concurrency/time-series scan của dashboards, alerts, ad-hoc queries.
- `egress`: traffic cross-zone/region/provider giữa collector và backend hoặc tải report.
- `operations`: vận hành HA, capacity, backup, audit, incident response, nhân sự.

**Hóa đơn vendor có thể tính khác**: active series, samples, log bytes trước/sau nén, ingested spans hoặc storage GB-days, query compute, retention premium, per-seat. Phải xem **đơn vị tính hợp đồng hiện hành**, không đưa số tiền giả định vào ngân sách thật.

### 10.2. Metrics: ước lượng samples theo series

Với `N` series ổn định, scrape interval `s` giây, thời gian `T` giây:

\[
S_{\text{samples}}\approx N\times\frac{T}{s}.
\]

Ví dụ 100.000 series, interval 15 giây:

| Khoảng | Samples lý thuyết |
| --- | ---: |
| 1 phút | 400.000 |
| 1 giờ | 24.000.000 |
| 1 ngày | 576.000.000 |
| 30 ngày | 17.280.000.000 |

Điều kiện: số series không đổi, mọi scrape thành công, không có extra samples từ recording rules/restarts hoặc native histogram semantics khác. Thực tế phải đo series-created/churn, ingestion rates và sample sizes bằng backend telemetry.

### 10.3. Series count và sample count có thể bị tính phí riêng

Hai hệ thống đều 576 triệu samples/ngày:

~~~text
Hệ A: 100.000 series, scrape 15s.
Hệ B: 25.000 series, scrape 3.75s.
~~~

Giá trị `3.75s` là ví dụ toán học, không phải khuyến nghị cấu hình. Hai hệ có samples/day như nhau nhưng:

- A có nhiều active series/labels hơn, có thể tốn head/index memory hơn.
- B scrape thường xuyên hơn, có thể tăng HTTP/request/collector overhead.
- Mức độ churn khác có thể khiến storage/index cost khác nữa.

**Tối ưu series cardinality và tối ưu scrape frequency là hai quyết định khác nhau**. Giá thành phụ thuộc backend chứ không chỉ số sample.

### 10.4. Logs: raw bytes không bằng indexed storage bytes

Từ ví dụ `43.2 GB/day`:

~~~text
Raw ingest:         43.2 GB/ngày
30 ngày raw:        1.296 TB
Nếu 2 bản sao raw:  2.592 TB chỉ xét 2 copies
~~~

Nhưng backend thực có compression, overhead index/metadata, cache, WAL, compaction và object storage lifecycle. Không suy hóa đơn bằng cách chỉ nhân hai rồi coi là exact.

Một log line JSON có 500 bytes nhưng index 20 dynamic fields có thể tạo storage/query pressure cao hơn log line 500 bytes với 5 fields controlled. **Bytes là một chiều; indexed fields/stream cardinality là chiều khác**.

### 10.5. Traces: sampling giảm phần nào của đường chi phí?

Ví dụ `432 GB/ngày` spans raw tại app/receiver:

| Vị trí sampling | Lượng gửi tới Collector | Lượng giữ downstream khi 10% | Ghi chú |
| --- | --- | --- | --- |
| Head sampling trước export | Trung bình có thể khoảng 10% | Khoảng 43.2 GB raw/ngày | Có thể mất error hiếm |
| Tail sampling tại Collector | Có thể vẫn tới gần 100% | Khoảng 43.2 GB raw/ngày | Collector đã chịu network/buffer/processing |
| Backend sampling sau ingest | Có thể tới 100% | Tùy backend/storage behavior | Ingest/index charge có thể đã phát sinh |

Các số chỉ minh họa nếu sampling tương đối đồng đều và size mỗi trace như nhau. Tail sampling thường ưu tiên errors/latency nên **kích thước trung bình của traces giữ lại có thể khác** 10% bytes. Không đồng nhất 10% traces = 10% chi phí mọi lớp.

### 10.6. Chi phí truy vấn thường bị bỏ quên

Một dashboard muốn hiện 90 ngày dữ liệu cho 5.000 series ở bước thời gian 15 giây:

\[
5{,}000\times\frac{90\times86{,}400}{15}
=2{,}592{,}000{,}000
\]

điểm series×step ở mức minh họa. Không phải query engine nào cũng thực sự đọc đúng số samples đó: PromQL range evaluation, downsampling, indexes, caches và optimization khác nhau. Nhưng nó cho thấy **range dài + step nhỏ + nhiều series** có thể tạo request cực nặng.

Biện pháp:

- Chọn step phù hợp time range và độ phân giải cần.
- Dùng recording rules/rollups hoặc backend downsampling cho long range.
- Giới hạn query max series, memory/time/concurrency tại backend khi hỗ trợ.
- Tránh dashboard tự refresh mỗi vài giây với nhiều panels quét toàn cluster.
- Đo query duration, bytes scanned, returned series và error/throttle.

**Không chạy thử query nặng trên production để xem backend chịu đến đâu** nếu không có capacity test được phê duyệt.

### 10.7. Egress và replication

Một Collector ở region A gửi 200 GB/ngày logs/traces sang region B:

~~~text
Collector A → internet/private backbone → backend B
200 GB/day × 30 days = 6 TB/month data transfer (decimal)
~~~

Chi phí phụ thuộc cloud/network direction, region, nén, replication và hợp đồng. Nếu backend lại replicate ba vùng hoặc khách hàng tải exports, bill khác. Bảo vệ:

- Đặt collector/backend phù hợp data residency và traffic cost.
- Nén/batch/aggregate an toàn.
- Chỉ gửi remote những signals cần long-term storage.
- Phân vùng bằng region/tenant khi hợp lý.
- Không tắt encryption/TLS để tiết kiệm bytes.

### 10.8. Một bảng budget theo đơn vị

| Signal | Budget giả định | Đơn vị đo | Nơi enforce |
| --- | --- | --- | --- |
| Service metrics | 20.000 active series | series/service | Instrumentation + scraper/backend limits |
| Metrics ingest | 1 triệu samples/phút | samples/min | Receiver/backend contract |
| Application logs | 10 GiB/ngày | bytes/day | App/collector/ingest gateway |
| Traces | 5% normal success, ưu tiên errors | sampled traces | SDK/Collector + backend limit |
| Query | 10 concurrent queries | queries/service/tenant | Backend frontend/query scheduler |
| Raw metrics retention | 15 ngày | time/size | Prometheus/TSDB |
| Audit logs | Theo yêu cầu pháp lý | policy-specific | Audit pipeline, immutable/controlled archive |

**Toàn bộ số liệu chỉ là ví dụ để học.** Một đội có thể cần 200.000 series/service vì đặc thù; team khác chỉ cần 2.000. Hạn mức đúng xuất phát từ hiện trạng, tăng trưởng dự kiến, SLO và chi phí mà tổ chức chấp nhận.

### 10.9. Savings cần đo sau triển khai

Trước khi kết luận “giảm 30% chi phí”, ghi:

~~~text
Baseline 7 ngày:
  active series, series churn, samples ingested
  logs bytes accepted/dropped, traces spans exported
  local disk, remote storage, query CPU/latency
  cloud egress và billing units

Sau thay đổi:
  cùng metrics ở khoảng thời gian so sánh phù hợp
  độ tin cậy alert/SLO và sự cố data gaps
  ảnh hưởng các tenants khác
~~~

So sánh cần điều chỉnh theo traffic tăng/giảm, deployments và retention cleanup delay. **Giảm bill cùng lúc giảm traffic không tự chứng minh policy tối ưu**; cần attribution.

## 11. Ngân sách telemetry theo tenant và cơ chế quản trị

### 11.1. Tenant là một khái niệm phải định nghĩa

Trong cluster nhiều nhóm, tenant có thể là:

- Kubernetes namespace.
- Service hoặc tập services.
- Team/owner trong catalog.
- Một cluster/environment.
- Một account/project của observability backend.

Namespace không phải lúc nào tương đương team: một team có 5 namespaces và một namespace shared platform phục vụ mọi team. Cần **mapping owner → namespaces/services → telemetry accounts** do platform quản lý. Nếu chỉ dựa một label `team` do developer tự gắn, quota/chargeback có thể bị mạo danh.

### 11.2. Budget nên có nhiều chiều

Ví dụ bảng vận hành:

| Tenant | Active series | Logs GB/day | Traces GB/day | Query concurrency | Retention raw | Owner |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| checkout | 50.000 | 15 | 5 | 5 | 14 ngày | Checkout team |
| analytics | 20.000 | 5 | 2 | 3 | 7 ngày | Data team |
| platform | 100.000 | 20 | 8 | 10 | 30 ngày | Platform |

Bảng chỉ là **giả định**, không phải budget thực của công ty hoặc mặc định một backend. Đọc budget như một gói thỏa thuận gồm:

- Ngưỡng cảnh báo sớm, hard cap nếu có.
- Ai được duyệt tăng.
- Khi vượt, backend **drop, reject, throttle hay tính phí thêm**?
- Dữ liệu nào luôn phải được bảo vệ (SLO/security audit)?
- Cơ chế attribution và cách xử lý dữ liệu không xác định owner.

### 11.3. Showback, chargeback và ownership

**Showback:** hiển thị chi phí sử dụng theo team, nhưng chưa chuyển phí. **Chargeback:** phân bổ khoản chi phí vào ngân sách team.

Để công bằng:

- Đừng tính logs của DaemonSet platform hoàn toàn cho namespace nơi Pod đang chạy nếu chi phí thuộc hạ tầng chung.
- Tách query cost do một dashboard platform quét mọi tenants khỏi ingestion cost của từng tenant.
- Không trộn metrics test/staging/prod trong cùng service name mà không có environment label.
- Theo dõi dữ liệu từ resource bị xóa nhưng vẫn tồn tại trong retention.
- Có quy tắc cho owner chuyển team/namespace hoặc service bị đổi tên.

**Attribution không chuẩn dẫn đến hành vi né quota** (đổi label để tránh bill) và gây mâu thuẫn giữa đội vận hành.

### 11.4. Ngoại lệ tăng telemetry budget phải có TTL

Tình huống on-call cần tăng logs DEBUG cho `checkout` trong 2 giờ. Một yêu cầu nên có:

~~~text
Exception ID: OBS-EX-042
Service: checkout
Environment: production
Why: Điều tra lỗi thanh toán hiếm
Allowed change: bật DEBUG cho 1 replica / sampled requests
Max duration: 2 giờ (deadline UTC rõ)
Owner: checkout on-call
Approver: observability + security theo độ nhạy
Data sensitivity: redaction PII/token đã test
Rollback: tự hạ về WARN/INFO, verify log rate
Cost cap: bytes/min và alert khi chạm ngưỡng
~~~

Đây là **mẫu nghiệp vụ**, không phải Kubernetes CRD. Kubernetes không tự hiểu một `expiresAt` tự định nghĩa. Nếu cần rollback tự động, phải có GitOps/controller/automation hoặc người trực có runbook và kiểm chứng expiry.

### 11.5. Không được để quota làm mất critical telemetry âm thầm

Nếu log backend áp `10GiB/day` rồi drop mọi records sau ngưỡng, một incident xảy ra lúc cuối ngày có thể **mất hoàn toàn ERROR logs**. Thiết kế tốt cần:

1. Có control ưu tiên/dành ngân sách cho ERROR/SECURITY/AUDIT theo policy.
2. Sampling chủ yếu từ DEBUG/INFO thành phần ít giá trị.
3. Metrics SLO đáng tin và cảnh báo độc lập với logs.
4. Alert ingest throttling/dropped items.
5. Incident override có hạn và phê duyệt.
6. Backpressure và queue capacity để tránh Collector OOM.

**“Chi phí không vượt trần” không phải thành công nếu hệ quan sát không còn nhìn thấy lỗi quan trọng.**

### 11.6. Budget theo đường đi thật

Một namespace có ResourceQuota CPU/memory nhỏ nhưng gửi traces tới Collector chung và remote SaaS:

~~~text
Namespace quota:  CPU/memory hợp lệ
OTLP receiver:    không có per-tenant limit
SaaS backend:     billed theo ingested spans
→ bill có thể tăng mà ResourceQuota không hề báo lỗi.
~~~

Muốn budget thật, cần mapping namespace/service identity tới Collector/gateway/backend account, xác định nơi enforce bytes/samples/spans và kiểm chứng traffic không bypass được điểm đó.

## 12. Dashboard, alert và queries cũng cần ngân sách

### 12.1. Dashboard đẹp vẫn có thể tạo sự cố

Một dashboard gồm 30 panels, mỗi panel query toàn cluster cho 90 ngày và auto-refresh 5 giây có thể bão hòa query frontend. Kể cả khi raw ingest đã được giới hạn, **query workload** vẫn có thể làm các nhóm khác không xem được số liệu đúng lúc sự cố.

Thiết kế:

- Đặt khoảng thời gian mặc định vừa đủ (ví dụ 1–6 giờ cho on-call).
- Giới hạn max data points/step theo time range và backend support.
- Ưu tiên recording rules cho dashboard quan trọng, queries lặp.
- Có per-tenant query concurrency/time/memory limits.
- Không hiển thị per-Pod UID series toàn cluster trong mọi panel mặc định.
- Test dashboard trên staging dữ liệu đại diện và trong phạm vi quyền.

### 12.2. Công thức percentile sai dẫn đến quyết định sai

Không nên tính p99 toàn hệ bằng:

~~~text
p99 của Pod A = 100ms
p99 của Pod B = 800ms
average(p99A, p99B) = 450ms
~~~

Giá trị 450ms **không có nghĩa là p99 của tổng requests**. Với classic histogram, có thể tính:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

Ví dụ yêu cầu metric classic histogram buckets đã được instrument đúng; native histogram có query syntax/semantics khác. Aggregation nên dựa **bucket distributions**, không lấy trung bình của p99 riêng từng Pod. Khi thay đổi buckets/sampling, cũng cần kiểm thử ý nghĩa SLO.

### 12.3. Đừng xóa tín hiệu alerting khi tối ưu

Trước khi drop metric:

~~~text
Metric X → recording rule Y → alert Z → on-call paging
                       └── dashboard capacity
~~~

Nếu lọc Metric X mà không thay Y/Z, alert có thể chuyển sang `NoData` hoặc âm thầm không báo. Trình tự:

1. Tìm queries/rules/alerts phụ thuộc.
2. Có metric/rollup thay thế và regression tests.
3. Đánh giá alert silence/NoData behavior của nền tảng.
4. Chuyển dashboard/alert trước khi drop raw metric.
5. So sánh dữ liệu cũ/mới trong cửa sổ chồng lắp.
6. Gỡ raw metric sau khi ký nhận đủ coverage.

**NoData không mặc định là OK** cho alert SLO hay hệ thống critical.

### 12.4. Error budget và burn-rate alerts

Một SLO alert có thể dựa trên error ratio trong 5 phút và 1 giờ. Nếu scrape interval bị tăng lên 10 phút hoặc chỉ giữ rollup mỗi giờ, alert có thể mất khả năng phát hiện đợt lỗi ngắn.

- Chọn scrape interval/rule evaluation theo SLO windows.
- Retain raw/short-term aggregate đủ cho on-call.
- Giữ long-term aggregates để đo error budget theo tháng/quý.
- Alert khi scrape failed, samples dropped, remote-write lag.
- Không xóa `le` bucket label cần cho classic histogram quantile.

Giảm cardinality nghĩa là **xóa dimensions không cần thiết**, không phải xóa độ phân giải phục vụ SLO đã cam kết.

### 12.5. Query isolation trong môi trường nhiều tenant

Nếu một ad-hoc query nặng chiếm RAM/CPU query frontend dùng chung, tenants khác có thể bị timeout. Ngoài query limits:

- Có query fairness/priority theo tenant nếu backend hỗ trợ.
- Tách long-range analytics khỏi on-call interactive queries.
- Cache/recording rules cho dữ liệu tổng hợp được hỏi thường xuyên.
- Giới hạn regex match rộng, số series đầu vào và time range.
- Theo dõi top query consumers/latency bằng identity đáng tin.
- Bảo vệ quyền xem data tenant khác, không chỉ giới hạn compute.

**Query isolation là một phần của multi-tenancy**, không chỉ tính năng UI.

### 12.6. Data gaps do scrape, retention hay sampling?

Một dashboard không có dữ liệu có thể do:

~~~text
Pod/target down
→ Metrics endpoint không accessible

Prometheus scrape limit vượt
→ Scrape failed; dữ liệu mất

Metric relabel drop
→ Metric đã bị loại có chủ đích/nhầm

Remote-write backlog
→ Local có data, remote chậm hoặc mất

Retention hết hạn
→ Query quá khứ không còn raw samples

Query label filter sai
→ Series vẫn có nhưng selector không match
~~~

Vì vậy **NoData không phải một loại lỗi duy nhất**. Phân biệt đường thu và nơi dashboard đang đọc.

## 13. Runbook chẩn đoán cardinality, ingest và chi phí tăng đột biến

### 13.1. Sơ đồ chẩn đoán

~~~mermaid
flowchart TD
    A["Observability OOM / lag / bill tăng / query chậm"] --> B{"Signal nào bị ảnh hưởng?"}
    B --> M["Metrics: active series, churn, samples/s"]
    B --> L["Logs: bytes/s, streams, indexed fields"]
    B --> T["Traces: spans/s, sampling, collector queue"]
    B --> Q["Queries: range, step, returned series, concurrency"]
    M --> C["Khoanh vùng job/target/service/labels"]
    L --> C
    T --> C
    Q --> C
    C --> D["Xác nhận release/time window/tenant attribution"]
    D --> E{"Critical SLO/audit signal?"}
    E -->|Có| F["Giữ tín hiệu, giảm nhãn/chiều hoặc mở capacity có kiểm soát"]
    E -->|Không| G["Filter/sample/retention hoặc query optimization"]
    F --> V["Test positive + negative + dashboards/alerts"]
    G --> V
    V --> R["Canary, observe, GitOps reconcile, rollback nếu mất dữ liệu"]
~~~

### 13.2. Bước 1 — Xác định thời điểm và phạm vi

Ghi:

~~~text
Incident timestamp:
Cluster/environment:
Signal: metrics / logs / traces / queries
Backend/data source:
Tenant/service/job:
Symptom: OOM / 429 / backlog / query timeout / cost alert
Last deployments/instrumentation changes:
Affected dashboards/alerts/SLOs:
Security/audit retention concerns:
~~~

Phải biết **giá trị baseline trước thay đổi**. Một đợt tăng traffic bình thường có thể tăng samples/logs nếu cardinality/bytes per request không đổi; còn bùng nổ `request_id` labels thường làm series created tăng bất thường so với request volume.

### 13.3. Bước 2 — Lệnh Kubernetes chỉ đọc

Tùy namespace của observability stack và quyền được phép:

~~~bash
kubectl config current-context
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get deploy,daemonset,statefulset
kubectl -n monitoring get events --sort-by=.metadata.creationTimestamp
kubectl -n monitoring top pods
~~~

`monitoring` chỉ là ví dụ namespace. `kubectl top` phụ thuộc metrics-server và quyền; nó **không** hiển thị số series Prometheus hoặc log ingest. Không cần truy xuất Secret/kubeconfig để phân tích cardinality.

Nếu Pod metrics backend restart/OOM, có thể xem `describe` và logs **đã được phân quyền**, nhưng tránh gửi raw logs có credentials/PII ra chat/ticket. Platform owner mới nên truy vấn toàn cluster/backend billing khi quyền tenant không đủ.

### 13.4. Bước 3 — Prometheus head series và churn

Tín hiệu cần xem trong dashboard/TSDB status theo phiên bản:

- Active/head series count.
- Series created/removed rate.
- Head memory, WAL growth và compaction.
- Scraped samples per target/scrape errors.
- Remote-write pending samples/retries/lag.
- Scrape duration và target count.

Prometheus có các internal metrics như `prometheus_tsdb_head_series` ở một số phiên bản, nhưng **tên và semantics cần xác minh với Prometheus version/remote backend**. Đừng giả định metric nào cũng tồn tại khi dùng agent mode hoặc managed metrics SaaS.

Một số câu hỏi:

~~~text
Series count tăng theo Pod count hợp lý?
Hay Pod count ổn định, series churn tăng nhiều lần?
Nhãn mới đến từ app instrumentation hay discovery relabel?
Histogram buckets tăng từ 10 lên 40?
KSM bật label/annotation allowlist quá rộng?
Recording rules mới tạo thêm series?
~~~

### 13.5. Bước 4 — Khoanh vùng job có cardinality tăng

Trong **sandbox hoặc job nhỏ được duyệt**, PromQL:

~~~promql
count({job="app-demo",__name__=~".+"})
~~~

~~~promql
topk(10, count by (__name__) ({job="app-demo",__name__=~".+"}))
~~~

Hãy xác minh query cost trước khi áp lên tenant có hàng triệu series. Backend lớn thường cung cấp TSDB/cardinality inspection UI hoặc reports tiết kiệm hơn việc chạy PromQL có selector cực rộng. Nếu chỉ biết job name, ưu tiên filter namespace/service/environment chính xác.

### 13.6. Bước 5 — Chặn chuỗi nhân từ gốc

Khi tìm thấy metric `http_requests_total{request_id=...}`:

1. Tạo bug/change request với service owner và histogram/counter semantics.
2. Sửa instrumentation bỏ request_id; route thành template, status thành bounded code/class.
3. Thêm test cardinality từ fixture/traffic patterns nhỏ.
4. Có thể drop metric debug **không critical** tại scrape trong giai đoạn tạm, kèm review.
5. Giữ metric tổng hợp thay thế cho SLO/alerts.
6. Rollout canary, đo series-created/head series/samples và cảnh báo.
7. Retain/chờ lifecycle dữ liệu cũ; không xóa blocks/TSDB live thủ công.

**Đừng chỉ dùng labeldrop khi có thể làm collision series**. Nếu source có hai counters theo user khác nhau, bỏ label user không tự cộng chúng.

### 13.7. Bước 6 — Remote-write backlog

Triệu chứng:

~~~text
Local scrape healthy
Remote-write queue pending tăng
Remote backend trả 429/503 hoặc network timeout
Grafana đọc remote thấy data tới trễ
~~~

Phân tích:

- Backend capacity/throttle và quota?
- Network egress/cross-region issue?
- Series/sample cardinality tăng?
- Queue/memory/retention của agent đủ?
- Recent write relabel rule làm data mất?
- Có gap trong remote data hay chỉ delay?

Mitigation:

- Giảm high-cardinality noncritical metrics từ nguồn.
- Tối ưu remote-write batching/retry theo vendor guidance.
- Điều chỉnh capacity/tenant quota khi có approval.
- Phân vùng/retention đúng tier.
- **Không tăng queue vô hạn** vì có thể OOM và mất dữ liệu; cần alert backlog age/dropped samples.

### 13.8. Bước 7 — Log ingestion và cardinality

Triệu chứng:

~~~text
Logs sent > logs accepted
Ingestion gateway 429
Log collectors queue đầy
Search backend chậm dù Pod app CPU bình thường
~~~

Điều tra:

- Service nào bật DEBUG mới?
- Dòng log có request body/stack trace dài bất thường?
- Log stream labels có trace_id/request_id/Pod UID không?
- Indexed JSON fields có giá trị vô hạn?
- Backend per-tenant ingestion/query limits có tác dụng?
- Mất logs ERROR/AUDIT không, dữ liệu có PII không?

**Không tắt toàn bộ log collection** để giảm báo động; giảm log level ở nguồn, filter/redact chính xác và đặt budget theo tenant.

### 13.9. Bước 8 — Trace backend và tail sampler

Khi trace storage tăng dù sampling 10%:

- Xác nhận 10% áp ở SDK/head, Collector tail hay backend.
- Có routes/errors được giữ 100% không?
- Traces có nhiều spans hoặc attributes lớn hơn trước không?
- Collector đang nhận full unsampled payload không?
- Tỷ lệ trace incomplete/spans dropped do load balancing, queues hoặc late arrivals?
- Retry/export errors có kéo dài retention tại queue không?

Đừng tự giảm sampling xuống 0.1% khi đang điều tra sự cố critical. Có thể giữ error/high-latency traces, giảm success ở routes ít giá trị, bảo vệ capacity và có TTL cho thay đổi.

### 13.10. Bước 9 — Dashboard đột nhiên chậm

Một query quét 6 tháng raw metrics ở bước 15s có thể:

- Vượt query timeout.
- Tạo hàng triệu/chục triệu samples phải evaluate.
- Bão hòa CPU/RAM frontend, ảnh hưởng các users khác.
- Trả nhiều labels/series khó đọc.

Hành động:

1. Xác định panel/time range, step, label matcher.
2. Xem query plan/stats nếu backend hỗ trợ.
3. Dùng recording rules/rollups đúng ngữ nghĩa.
4. Thu hẹp service/route/namespace và số series hiển thị.
5. Giới hạn user/tenant query concurrency, không chặn on-call critical.
6. Kiểm tra cùng dashboard ở dữ liệu hot vs long-term.

Không thay p99 toàn hệ bằng average p99 của từng Pod chỉ để query chạy nhanh.

### 13.11. Bước 10 — Bill tăng sau khi retention giảm

Cần xác định:

- Retention đã apply ở local hay remote?
- Backend lifecycle thực sự xóa blocks/chunks khi nào?
- Có legal hold/backup/replica giữ data?
- Ingest tăng khiến storage vẫn lớn dù retention giảm?
- Query/egress mới tăng?
- Billing đơn vị active series thay vì GB storage?
- Đổi compression/index settings có tăng overhead?

Tối ưu bill phải dựa usage/cost reports của provider tương ứng, không chỉ xem YAML retention.

### 13.12. Bước 11 — Việc cần làm sau mitigation

Chỉ đóng incident khi:

- Active series/ingest/log bytes/query latency trở về ngưỡng được phê duyệt.
- Critical dashboards/alerts/SLO metrics có dữ liệu đúng.
- Scrape/remote-write/collector drop rates không tăng âm thầm.
- Traces lỗi có thể tìm lại được trong test có kiểm soát.
- Security/audit records chưa bị cắt trái quy định.
- Tenant khác không bị ảnh hưởng.
- Thay đổi đã vào GitOps/source of truth, có owner, expiry và rollback.
- Có postmortem về nguyên nhân instrumentation, collector hay backend.

## 14. Lab an toàn: tính cardinality, retention và chi phí từ fixtures nhỏ

### 14.1. Mục tiêu và nguyên tắc an toàn

Bài thực hành này **không deploy workload và không tạo tải**. Người học có thể hoàn thành bằng giấy/Markdown/terminal cá nhân nếu được phép:

1. Đếm số series từ một mẫu Prometheus exposition rất nhỏ.
2. Nhận ra label `request_id` làm tăng số series mà không tăng giá trị SLO.
3. Tính series budget của HTTP histogram khi nhân số Pods/route/method/status.
4. Tính số samples theo scrape interval.
5. Tính raw logs/traces bytes và retention ước tính.
6. Chọn thay đổi giảm chi phí mà vẫn giữ alert/trace correlation.
7. Viết các bước kiểm chứng với PromQL/telemetry backend **trên sandbox có dữ liệu nhỏ**, không chạy query toàn cluster.

Không chạy load tests, tạo 1 triệu series, phát log spam hoặc gửi traces vào Collector production. Lab nhằm **tính toán và kiểm tra thiết kế**, không benchmark backend.

### 14.2. Fixture A: metrics exposition

Giả sử ứng dụng xuất:

~~~text
# TYPE http_requests_total counter
http_requests_total{service="checkout",route="/orders/{id}",method="GET",status_class="2xx"} 120
http_requests_total{service="checkout",route="/orders/{id}",method="GET",status_class="5xx"} 3
http_requests_total{service="checkout",route="/cart",method="POST",status_class="2xx"} 72
http_requests_total{service="checkout",route="/cart",method="POST",status_class="5xx"} 5
~~~

Hỏi: có bao nhiêu **time series**, bao nhiêu **tổng giá trị counter** tại thời điểm snapshot và error ratio cho cửa sổ đó có xác định chính xác bằng snapshot này không?

**Gợi ý:**

- Có **4 series**, vì có bốn tổ hợp labels riêng.
- Tổng giá trị counter snapshot = `120+3+72+5=200`. Đây là giá trị tích lũy từ lúc counters bắt đầu/được reset.
- Không thể suy **error ratio trong 5 phút** chỉ từ một snapshot counter. Cần hai mốc hoặc `rate()/increase()` trên range cùng reset handling.

Với window có các increases đúng bằng các giá trị này (giả định riêng), error ratio = `(3+5)/200=4%`. Không suy 4% là rate thực chỉ từ counter snapshot.

### 14.3. Fixture B: nhãn độc nhất gây tăng cardinality

Giả sử ứng dụng thay thiết kế để gắn `request_id` unique cho mỗi request:

~~~text
http_requests_total{service="checkout",route="/orders/{id}",method="GET",status_class="2xx",request_id="r1"} 1
http_requests_total{service="checkout",route="/orders/{id}",method="GET",status_class="2xx",request_id="r2"} 1
http_requests_total{service="checkout",route="/orders/{id}",method="GET",status_class="2xx",request_id="r3"} 1
...
~~~

Nếu có đúng 200 requests và mỗi request ID duy nhất tạo một series mới, trong ví dụ đơn giản sẽ tạo **200 tổ hợp series thay vì 4**, và ngày hôm sau IDs mới lại tạo series mới. Việc metric label có request ID **không cần thiết để tính tỷ lệ lỗi theo route**.

Không “sửa” bằng cách `labeldrop request_id` trên hai hundred counters mà kỳ vọng Prometheus tự sum đúng. Sửa instrumentation để aggregate counters theo `service/route/method/status_class`; request ID thuộc logs/traces.

### 14.4. Bảng chọn label policy

| Field | Dùng làm metric label? | Lý do |
| --- | --- | --- |
| `service=checkout` | Có | Nhãn business service ổn định |
| `route=/orders/{id}` | Có nếu cần | Ít route templates, phục vụ SLO |
| `method=GET` | Có | Tập giá trị hữu hạn |
| `status_class=5xx` | Có | Tập giá trị hữu hạn |
| `request_id=r42` | Không | Unique per request |
| `user_email=...` | Không | High cardinality + PII |
| `pod_uid=...` | Chọn lọc | Hữu ích diagnostics nhưng churn |
| `cluster=prod-eu` | Có nếu cần cross-cluster | Có owner và danh mục giá trị |

**Tiêu chí không phải “có bao nhiêu labels” đơn lẻ**, mà là tích số tổ hợp và vòng đời của từng label theo số targets.

### 14.5. Bài tính histogram thực tế

Một service chạy 50 Pods, có:

~~~text
20 route templates
4 HTTP methods
5 status classes
classic histogram với 10 buckets (kể cả +Inf)
và 2 series _sum/_count cho mỗi bộ nhãn
~~~

Trần lý thuyết nếu mọi tổ hợp xuất hiện tại mọi Pod:

\[
50\times20\times4\times5\times(10+2)
=240{,}000\text{ series}.
\]

Nếu budget service này chỉ cho 100.000 active series, thiết kế chưa đáp ứng ở worst-case. **Không giảm ngay việc đo latency critical**. Hãy:

1. Đếm các route/method/status combinations thực.
2. Kiểm tra có đúng 10 buckets cần thiết không và khả năng native histograms.
3. Giữ metrics per-Pod latency ngắn hạn ở mức cần chẩn đoán; tạo rollup cấp service/route.
4. Loại labels không phục vụ SLO, ví dụ `pod_uid` trên những metric tổng hợp.
5. Dùng policy được backend hỗ trợ để tối ưu raw/long-term retention.
6. Đo active series/churn/truy vấn thực và regression alerts sau canary.

Không hứa sẽ giảm đúng từ 240.000 xuống 100.000 chỉ vì bỏ một label; số series thực tùy dữ liệu và cấu hình.

### 14.6. Bài tính samples khi đổi interval

Cho 240.000 series ổn định:

| Scrape interval | Samples/ngày |
| --- | ---: |
| 15 giây | 1.382.400.000 |
| 30 giây | 691.200.000 |
| 60 giây | 345.600.000 |

Tính bằng `240.000×86.400/interval`. Đổi 15s → 30s giảm samples lý thuyết một nửa, nhưng không tự giảm 240.000 active series. Trước khi đổi phải đánh giá alert windows, CPU spikes ngắn, scrape duration và nhu cầu on-call.

### 14.7. Bài tính logs

Giả sử 20 Pods, mỗi Pod phát 100 dòng/phút, trung bình 250 bytes/dòng:

\[
20\times100\times250=500{,}000\text{ bytes/phút}.
\]

Một ngày:

\[
500{,}000\times1{,}440=720{,}000{,}000
\text{ bytes}=0.72\text{ GB}.
\]

Giữ 30 ngày với tốc độ không đổi: **21.6 GB raw**, chưa nén/index/replication. Nếu DEBUG mode làm số dòng tăng 5 lần, **raw ingest gần 3.6 GB/day**, nếu các giả định khác không đổi.

### 14.8. Bài tính traces

100 requests/s × 5 spans/request × 800 bytes/span:

\[
100\times5\times800=400{,}000\text{ bytes/s}.
\]

Trong một ngày ≈ `34.56 GB raw`. Nếu head sampling đều 20% trước export, bytes xuất giảm về khoảng **6.912 GB/ngày** theo giả định. Nếu tail sampler nhận 100% rồi giữ 20% downstream, Collector vẫn có thể xử lý gần **34.56 GB/ngày** trước điểm quyết định.

Những phép tính này **không chứng minh mọi trace size hoặc mọi error policy có kết quả giảm đúng 20%**.

### 14.9. Bảng thiết kế retention

Hãy điền vào bài lab:

| Signal | Thời gian nóng | Tổng hợp dài hạn | Mục tiêu |
| --- | --- | --- | --- |
| HTTP error ratio counters | 14 ngày ở độ phân giải cao | 6 tháng rollups | SLO và error budget |
| Pod CPU/memory raw | 7 ngày | 3 tháng workload-level | Node/Pod troubleshooting |
| DEBUG logs | 1 ngày | Không | Incident ngắn |
| ERROR logs | 14 ngày | Error counters 6 tháng | Root-cause + trend |
| Success traces | 3 ngày | Không | Ví dụ đường đi bình thường |
| Audit events | Theo tổ chức | Theo policy | Tuân thủ và forensics |

Đây là **câu trả lời mẫu**, không phải mặc định pháp lý hay chính sách cụ thể của một công ty. Người học cần điều chỉnh theo tần suất sự cố, RTO/RPO, quy định bảo vệ dữ liệu và hợp đồng.

### 14.10. Optional: xem dữ liệu read-only ở sandbox

Nếu đã có quyền đọc trong sandbox/monitoring stack:

~~~bash
kubectl config current-context
kubectl -n monitoring get pods
kubectl -n monitoring get services
kubectl -n monitoring get events --sort-by=.metadata.creationTimestamp
~~~

Trong Prometheus **job nhỏ** được duyệt:

~~~promql
count({job="app-demo",__name__=~".+"})
~~~

~~~promql
topk(5, count by (__name__) ({job="app-demo",__name__=~".+"}))
~~~

Không query all series, không dump auth tokens, không sửa Prometheus configuration live và không gửi telemetry thật của tenants khác vào bài thực hành. Nếu không có sandbox, **lab offline đã đủ**.

### 14.11. Kiểm thử một thay đổi trước production

Giả sử định bỏ `request_id` khỏi instrumentation. Một checklist test:

~~~text
Positive:
  GET /orders/{id} vẫn có http_requests_total
  counter tăng khi request tăng
  5xx rate metric vẫn tính được

Negative:
  metrics output không còn request_id/user_id/raw URL
  series không tăng tuyến tính theo số request unique
  log/trace correlation vẫn có dữ liệu đã được phép

Operational:
  alerts SLO không NoData
  remote-write backlog không tăng
  dashboard latency không mất route labels cần thiết
  cost/series-created giảm so baseline phù hợp traffic
~~~

Không cần tạo hàng triệu requests để chứng minh label policy; một fixture vài chục requests với IDs khác nhau có thể xác nhận rằng **metric labels không phụ thuộc request ID**.

## 15. Case study: thêm nhãn request ID làm quá tải observability cluster

### 15.1. Bối cảnh ban đầu

Hai nhóm `checkout` và `payments` dùng chung:

~~~text
Kubernetes:
  checkout: 40 replicas, HPA có thể tăng khi peak
  payments: 20 replicas, SLO p99 nghiêm ngặt

Shared observability:
  Prometheus scrape 15s
  remote-write tới long-term TSDB
  log collector DaemonSet
  trace backend với tail sampling
  dashboard chung cho on-call
~~~

Nhóm checkout muốn liên kết metric với request cụ thể. Một bản phát hành instrument histogram latency bằng `request_id` và `raw_path`; đồng thời bật DEBUG logs cho mọi Pod để “dễ điều tra”.

### 15.2. Metric trước thay đổi

~~~text
http_request_duration_seconds_bucket{
  service="checkout",
  route="/orders/{id}",
  method="GET",
  status_class="2xx",
  le="0.25"
}
~~~

Giả định số chiều:

~~~text
40 Pods × 12 route templates × 4 methods × 5 status classes
× (10 bucket series + 2 sum/count series)
= 115.200 series (trần theo ví dụ)
~~~

Không phải mọi tổ hợp sẽ xuất hiện thật, nhưng số này có thể dùng làm budget estimate cho classic histogram. `request_id` không có trong metric vì correlation từng giao dịch dùng logs/traces.

### 15.3. Metric sau thay đổi

~~~text
http_request_duration_seconds_bucket{
  service="checkout",
  route="/orders/7ad.../payment?coupon=ABCD",
  request_id="req-unique-43892",
  user_id="user-10998",
  method="GET",
  status_class="2xx",
  le="0.25"
}
~~~

Mỗi request có IDs/URLs mới. Tất cả các buckets của histogram cũng lặp theo các labels. Trong tình huống giả định, **active series tăng từ khoảng 100.000 lên 1,8 triệu** và series churn tăng mạnh sau deploy; sự khác biệt là kết quả mô phỏng, không phải số đo cluster thật.

### 15.4. Dấu hiệu sự cố

| Thời gian | Dấu hiệu giả định | Tầng |
| --- | --- | --- |
| 10:00 | Deploy checkout instrumentation mới | Application |
| 10:03 | Series created/s và head series tăng nhanh | Prometheus |
| 10:05 | Prometheus memory và WAL writes tăng | Local TSDB |
| 10:07 | Remote-write queue pending tăng, backend throttling | Ingest/Network |
| 10:10 | Dashboard SLO của checkout và payments chậm/NoData | Query/Alert |
| 10:12 | DEBUG log ingest tăng từ 8 lên 65 GB/ngày theo tốc độ tức thời | Log pipeline |
| 10:15 | Trace tail sampler buffer tăng trong peak/errors | Collector |
| 10:20 | On-call kiểm tra được release và root-cause instrumentation | Incident response |

Con số `65 GB/ngày` ở đây là **tốc độ quy đổi theo phút/giờ quan sát**, không chứng minh cả ngày đã thực sự ingest 65 GB. Cần phân biệt rate và tổng billing.

### 15.5. Vì sao nhóm payments cũng bị ảnh hưởng?

Checkout và payments có thể khác namespaces, CPU/memory quotas đều hợp lệ, nhưng dùng chung:

- Prometheus memory/compaction/remote-write.
- Query frontend của dashboards/alerts.
- Log collector network/CPU.
- Long-term telemetry backend tenant/account.

Do đó một tenant gây **cardinality/ingest shock** có thể làm tenant khác không xem được dữ liệu lúc đang cần. Đây là **noisy neighbor trong hệ quan sát**, không phải scheduler placement hay ResourceQuota CPU thông thường.

### 15.6. Các cách xử lý sai

**Sai 1 — Chỉ tăng RAM Prometheus:**

Có thể giảm OOM tạm thời nhưng series mới tiếp tục xuất hiện, bill remote backend vẫn tăng; không xử lý root cause.

**Sai 2 — `labeldrop: request_id` trong metric relabeling mà không kiểm thử:**

Nhiều series khác nhau có thể thành cùng labelset; counters/histogram samples có thể không được aggregate đúng. Có nguy cơ kết quả SLO sai.

**Sai 3 — Xóa mọi latency histograms và errors logs:**

Giảm ingest nhưng làm mất alerting/incident context, ảnh hưởng payments lẫn checkout.

**Sai 4 — Giảm retention từ 30 ngày xuống 1 ngày và mong hết sự cố ngay:**

Không xử lý active head series/WAL hiện tại hoặc truy vấn ngắn hạn. Dữ liệu cũ cần lifecycle delete, có thể còn ở remote backend.

**Sai 5 — Tắt audit logs để giảm pipeline load:**

Làm mất security evidence; không chấp nhận nếu trái policy và compliance.

### 15.7. Phương án khắc phục theo tầng

1. **Incident triage:** bảo vệ alert SLO critical, xác nhận cluster/data source, backup truy cập dashboard tối thiểu.
2. **Khoanh vùng:** so sánh time series created/head, targets và checkout release timeline; xác nhận `request_id/raw_path` là labels mới.
3. **Ứng dụng:** rollback instrumentation hoặc phát hành bản sửa **route templates + không có request_id/user_id labels**.
4. **Prometheus:** nếu cần tạm thời, drop **metric debug không critical** ở scrape, không phá metric SLO.
5. **Logs:** trở về INFO/WARN, DEBUG có sampling/TTL cho một canary replica nếu thật sự cần.
6. **Traces:** giữ errors/slow requests hợp lý, giảm success spans theo budget; không làm tail collector OOM.
7. **Remote:** quan sát backlog, 429, retries và restore datasources/alerts.
8. **Query:** dùng service-level recording rules, tránh dashboard quét toàn raw series.
9. **Retention:** thiết kế raw Pod/debug ngắn hạn và service rollups lâu hơn sau khi hệ thống ổn định.
10. **Security:** kiểm tra raw URL/user_id có PII/token không; nếu có, thực hiện incident data exposure review và xóa/rotate theo quy trình.

**Không xóa TSDB blocks/WAL bằng thao tác thủ công lên volume production**. Chờ cơ chế retention/compaction hoặc làm theo runbook của backend/owner.

### 15.8. Tiêu chí xác nhận hồi phục

~~~text
Functional:
  checkout/payments dashboards có dữ liệu nhất quán
  alerts SLO không NoData và vẫn detect lỗi

Metrics:
  head series / series created rate giảm theo deployment canary
  scrape success, WAL/remote-write queues ổn định

Logs:
  bytes/s giảm, ERROR/security events không bị drop
  không còn token/raw PII trong new logs

Traces:
  error/slow traces còn có thể tìm đúng
  Collector queue/dropped spans trong budget

Economics:
  remote ingest, query cost, retention trend so với baseline
  bill thực đối chiếu khi có billing lag
~~~

Không tuyên bố “giảm đúng 90% chi phí” từ số head series nếu backend chủ yếu tính phí log bytes, query compute hoặc active series theo cách khác. **Phải đối chiếu đúng đơn vị bill và đường ingestion thực**.

### 15.9. Phòng ngừa tái diễn

- Instrumentation review cho mọi label mới.
- CI cardinality budget tests bằng fixtures có nhiều request IDs.
- Cấm raw URL, user_id, request_id trong metrics labels.
- Monitoring active series, churn, sample count và remote-write backlog.
- Log level DEBUG có owner và TTL.
- Per-tenant ingest/query budgets với alert khi throttling/drops.
- Recording rules/SLO tests giữ alerts khi thay metrics.
- Source of truth cho retention tiers và security audit policy.
- Canary rollout telemetry changes trước production-wide instrumentation.

**Bài học:** telemetry là một shared production resource. Thêm label không phải thay đổi vô hại; nó có thể làm tăng RAM, storage, query latency, hóa đơn và phá năng lực quan sát của nhóm khác.

## 16. Những ngộ nhận thường gặp

**“Mỗi metric là một time series.”** Sai. Metric name với nhiều tổ hợp labels có thể tạo rất nhiều series.

**“Thêm một label chỉ tăng một series.”** Sai. Nó có thể nhân số tổ hợp, tùy số giá trị và tương quan với labels khác.

**“Số series đúng bằng tích cardinality mọi label.”** Không chắc. Tích là trần giả định mọi tổ hợp xuất hiện; giá trị thực phụ thuộc traffic/targets.

**“Series count và samples/s là cùng đại lượng.”** Sai. Scrape interval thay đổi samples/s nhưng không nhất thiết đổi số series.

**“Không có Pod mới thì cardinality không thể tăng.”** Sai. App labels/user IDs/URLs có thể tạo series mới trong Pods hiện có.

**“Active series thấp nghĩa series churn thấp.”** Sai. Pods/Jobs tạm có thể tạo/xóa series rất nhanh.

**“Classic histogram chỉ tạo một series cho mỗi route.”** Sai. Mỗi bucket, `_sum` và `_count` có thể là series khác nhau.

**“Native histogram luôn dùng đúng số series như classic histogram.”** Sai. Representation/compatibility/price có thể khác, cần xác minh backend.

**“request_id là metric label tốt để debug.”** Thường sai. Unique per request làm cardinality bùng nổ; dùng logs/traces/exemplars.

**“raw URL và route template giống nhau về cardinality.”** Sai. Raw URL thường chứa IDs/query string vô hạn.

**“Kube-state-metrics nên xuất tất cả annotations để không mất thông tin.”** Không nên. Cần allowlist, tránh churn và PII.

**“Đã bỏ label tại Collector thì application không còn tạo series thừa.”** Sai. Chi phí source/export đã phát sinh; nên sửa instrumentation.

**“labeldrop request_id tự cộng các counters đúng.”** Sai. Series collisions có thể làm số liệu sai.

**“Recording rule tự xóa raw time series.”** Sai. Nó tạo series mới; cần retention/filtering riêng.

**“write_relabel_configs giảm local TSDB RAM ngay.”** Sai. Nó lọc remote-write, không tự giảm local ingestion.

**“sample_limit vượt thì chỉ drop những samples xấu.”** Không mặc định. Scrape có thể thất bại và làm mất tín hiệu tốt; cần canary/alert.

**“Một scrape interval dài hơn luôn tốt.”** Không. Dễ bỏ lỡ peak ngắn và làm hỏng alert evaluation windows.

**“Prometheus query count toàn cluster không gây tải.”** Sai. Selector rộng có thể rất đắt trên TSDB lớn.

**“Metrics cardinality là vấn đề logs/traces y hệt.”** Sai. Logs còn có bytes/index/streams, traces có spans/attributes/sampling và ingestion khác.

**“Loki stream labels có thể chứa trace_id để search nhanh.”** Có thể gây stream cardinality cực cao; thường để ID trong body/structured metadata.

**“Log rotation giới hạn tốc độ ứng dụng ghi log.”** Sai. Rotation quản file size/lifecycle, không cap throughput.

**“Logs giữ 30 ngày nghĩa đã lưu mọi Event Kubernetes 30 ngày.”** Không. Kubernetes Events có TTL/vòng đời riêng, cần collector nếu muốn archive.

**“Kubernetes Events tương đương API audit logs.”** Sai. Events là thông báo trạng thái, audit ghi actor/API requests theo policy.

**“Tail sampling 10% làm Collector chỉ nhận 10% spans.”** Sai. Nó thường cần nhận/buffer trước quyết định.

**“10% sampled traces = đúng 10% bytes và 10% chi phí.”** Không. Span sizes/policy errors/lớp tính phí khác nhau.

**“Traces được sample đủ để tính chính xác error ratio SLO.”** Không nếu không có sampling methodology đúng; metrics counters thường là nguồn chính.

**“Giữ mọi trace error 100% luôn an toàn chi phí.”** Không. Error storm có thể bão hòa Collector/backend, cần budgets và alert.

**“Long-term p99 bằng trung bình p99 của Pods.”** Sai. Cần histogram/distribution aggregation đúng.

**“Đổi retention là xóa dữ liệu ngay lập tức.”** Không chắc. Blocks/chunks/backups/legal hold có lifecycle riêng.

**“Prometheus retention local điều khiển remote-write backend.”** Sai. Remote retention do backend riêng cấu hình.

**“Giảm retention 30 ngày xuống 7 ngày làm bill giảm ngay 77%.”** Không. Chi phí còn phụ thuộc ingest, index, billing model và xóa vật lý.

**“Storage bytes là thành phần giá duy nhất.”** Sai. Ingest/active series/query/egress/replication/ops cũng có thể tính tiền.

**“CPU quota của Pod giới hạn log ingest cost.”** Sai. I/O-bound app có thể phát logs/metrics vượt ngân sách downstream.

**“Một namespace ứng với một billable tenant độc lập.”** Không mặc định. Backend identity/account có thể dùng chung nhiều namespaces.

**“Gắn label team do developer tự sửa là attribution đáng tin.”** Không nếu thiếu admission/identity protection.

**“Drop tất cả logs sau budget không ảnh hưởng incident response.”** Sai. Có thể mất ERROR/security records.

**“NoData dashboard đồng nghĩa mọi thứ vẫn bình thường.”** Sai. Có thể scrape/drop/retention/query mismatch.

**“Giảm cardinality thành công khi dashboard hết chậm, không cần test alerts.”** Sai. Alert có thể mất metric và không còn paging.

**“Dùng RecordingRule dài hạn tự động giảm chi phí.”** Không nếu raw data vẫn được giữ và rule tạo thêm series.

**“Đặt per-query limit có thể chữa series churn lúc ingest.”** Sai. Nó bảo vệ query plane, không phải source/ingest path.

**“Retention/security audit có thể do bất kỳ developer tự giảm.”** Không. Cần policy quyền, pháp lý/compliance và audit approvals.

**“Giảm bill theo mùa traffic thấp chứng minh tối ưu labels.”** Không. Cần baseline normalized và usage decomposition.

## 17. Bài tập tự kiểm tra và đáp án gợi ý

### Bài tập 1 — Định nghĩa series

Một metric `http_requests_total` có labels `route` (5 giá trị), `method` (2 giá trị), `status_class` (3 giá trị). Có tối đa bao nhiêu series trong một target nếu mọi tổ hợp xuất hiện?

**Đáp án:** `5×2×3=30` series cho metric ở target đó. Đây là trần, chưa tính labels thêm từ target/instance.

### Bài tập 2 — Thêm dimension lớn

Metric bài 1 thêm `user_id` có 10.000 giá trị độc lập. Trần lý thuyết thành bao nhiêu?

**Đáp án:** `30×10.000=300.000` series. Thực tế không chắc mọi tổ hợp xảy ra; không nên dùng `user_id` làm metric label.

### Bài tập 3 — Nhãn per-request

Tại sao `request_id` nguy hiểm hơn `method`?

**Đáp án:** `method` có tập nhỏ hữu hạn; `request_id` thường unique với mỗi request, làm tăng series churn và có thể tạo thêm series liên tục.

### Bài tập 4 — Route templates

Ứng dụng đo route `/users/123/orders/987` và `/users/456/orders/654`. Nên đổi label `path` thế nào?

**Đáp án:** Gộp theo route template như `/users/{userId}/orders/{orderId}`; giữ IDs chi tiết trong traces/logs với quyền phù hợp.

### Bài tập 5 — Targets nhân cardinality

Một target xuất 80 series; 25 replicas có cùng metric schema, mỗi target có `instance` khác. Số series ước tính?

**Đáp án:** `80×25=2.000` nếu không có giảm/duplicate và target label riêng. Target labels cũng góp vào identity.

### Bài tập 6 — Classic histogram

Một histogram có 8 `_bucket` series cùng 1 `_sum` và 1 `_count`. Có 600 bộ nhãn khác nhau. Có bao nhiêu series?

**Đáp án:** `600×(8+2)=6.000` series, giả định 8 buckets gồm các boundaries được xuất đầy đủ.

### Bài tập 7 — Native histogram

Có thể áp hệ số 10 của classic histogram cho mọi native histogram không?

**Đáp án:** Không. Native histograms biểu diễn samples khác; phải xem client/exporter/backend version và pricing/support.

### Bài tập 8 — Active series vs churn

Hai hệ cùng có 100.000 active series. A tạo 100 series mới/giờ; B tạo 100.000 series mới/giờ do Pods liên tục thay. Hệ nào có thể chịu chi phí index/WAL lớn hơn?

**Đáp án:** B có nguy cơ chi phí metadata/churn cao hơn, dù active series bằng A; cần đo rate created/removed.

### Bài tập 9 — Scrape samples/ngày

50.000 series ổn định, scrape mỗi 30 giây. Bao nhiêu samples/ngày?

**Đáp án:** `50.000×86.400/30=144.000.000` samples/ngày, nếu scrape thành công và không có samples bổ sung.

### Bài tập 10 — Giảm interval hay giảm cardinality?

Một job có 20.000 series, scrape mỗi 15s. Đổi interval 30s, series count có giảm một nửa chắc chắn không?

**Đáp án:** Không. Samples/day lý thuyết giảm một nửa, active series vẫn có thể khoảng 20.000.

### Bài tập 11 — Pod churn

Một CronJob tạo 500 Pod UIDs/ngày; mỗi Pod xuất 100 series có label `pod_uid`. Mỗi ngày có bao nhiêu series identity mới theo giả định?

**Đáp án:** `500×100=50.000`, dù số Pod đồng thời có thể thấp.

### Bài tập 12 — KSM annotation allowlist

Vì sao không nên đưa annotation `build_timestamp` và `ticket_description` vào mọi kube-state-metrics series?

**Đáp án:** Values thay liên tục/free-text có thể tăng churn/cardinality, PII hoặc nội dung nhạy cảm. Chỉ allowlist labels/annotations cần thiết.

### Bài tập 13 — Metric relabel vs write relabel

Bạn drop metric ở `write_relabel_configs`. Local Prometheus head series có tự giảm ngay không?

**Đáp án:** Không. Remote-write filter sau local TSDB ingestion; muốn giảm local cần lọc từ source hoặc trước local ingest theo cách đúng.

### Bài tập 14 — `labeldrop` và counters

Hai series `requests_total{user="A"}=10` và `requests_total{user="B"}=20`. Xóa label `user` có tự tạo counter 30 không?

**Đáp án:** Không. Có thể thành duplicate labelsets/inconsistent samples. Phải aggregate đúng ở nguồn/engine hỗ trợ, tốt nhất sửa instrumentation.

### Bài tập 15 — Recording rules

Bạn tạo `sum by(service)(rate(...))` recording rule nhưng vẫn scrape raw per-request-ID metrics. Series raw có biến mất không?

**Đáp án:** Không. Recording rule tạo series mới; cần sửa/drop raw source và retention strategy riêng.

### Bài tập 16 — Scrape sample limit

Một target vượt `sample_limit`, Prometheus đánh dấu scrape failed. Đây có phải cơ chế tự tổng hợp những samples dư không?

**Đáp án:** Không. Có thể làm mất cả tín hiệu hợp lệ; đây là cầu chì, cần monitor failures và sửa source.

### Bài tập 17 — Chọn label hữu ích

Cho các labels `service`, `status_class`, `route_template`, `request_id`, `email`, `cluster`. Chọn labels thích hợp cho SLO error ratio.

**Đáp án:** Thường `service`, `status_class`, `route_template` và `cluster` nếu cần phân vùng. Không dùng `request_id`/`email`.

### Bài tập 18 — Logs bytes

10 Pods × 150 dòng/phút × 400 bytes/dòng. Raw bytes/ngày?

**Đáp án:** `10×150×400×1.440=864.000.000` bytes/ngày ≈ **0.864 GB** thập phân, chưa nén/index.

### Bài tập 19 — Logs cardinality

Loki-style backend dùng `trace_id` làm index stream label. Điều gì xảy ra khi mỗi request có trace ID mới?

**Đáp án:** Số streams/labelsets tăng mạnh; nên giữ ID trong log body/structured metadata nếu backend hỗ trợ, labels index chỉ dùng dimensions bounded.

### Bài tập 20 — Log rotation

Giới hạn container log file 10MiB có làm ứng dụng không thể ghi 100MiB/giây nữa không?

**Đáp án:** Không. Rotation kiểm soát vòng đời/kích thước files, không phải runtime log write throughput. Cần giảm log emission ở nguồn và per-tenant ingest controls.

### Bài tập 21 — Head sampling

200 requests/s tạo mỗi request 5 spans, mỗi span 1KB. Head sampling 10% trước export. Raw telemetry gửi sau sampling khoảng bao nhiêu GB/ngày nếu đều?

**Đáp án:** Không sampling là `200×5×1.000×86.400=86.4 GB/ngày`. Head sampling 10% có thể còn khoảng **8.64 GB/ngày**, nếu mỗi trace cùng số spans/kích thước và tỷ lệ đều. Không coi là chính xác cho error traces.

### Bài tập 22 — Tail sampling

Cùng tải bài 21 nhưng 10% sampling được quyết định tại Collector sau khi nhận mọi spans. Collector có chỉ cần nhận 8.64 GB/ngày không?

**Đáp án:** Không. Nó vẫn có thể nhận/buffer gần 86.4 GB/ngày trước quyết định; downstream có thể giảm, tùy policies và errors.

### Bài tập 23 — Lỗi hiếm và sampling

Ứng dụng có một lỗi hiếm mỗi 100.000 requests. Head sampling 1% có chắc giữ trace lỗi không?

**Đáp án:** Không. Sampling xác suất có thể bỏ toàn bộ lỗi hiếm; cần event/error-focused tail sampling hoặc signal bổ sung, nhưng luôn bảo vệ budget.

### Bài tập 24 — Trace attributes

Span có nguyên `Authorization: Bearer ...` và SQL chứa email. Có thể giữ vì retention chỉ 3 ngày không?

**Đáp án:** Không. Credential/PII phải được loại/redact từ nguồn và bảo vệ bằng access/retention policies; TTL ngắn không làm lộ dữ liệu trở nên an toàn.

### Bài tập 25 — Logs vs Kubernetes Events

Một người muốn tra `FailedScheduling` sau 60 ngày chỉ bằng `kubectl get events`. Có đáng tin không?

**Đáp án:** Không. Kubernetes Events thường TTL ngắn, có thể gộp/expire. Cần event collector/archive phù hợp nếu muốn điều tra lịch sử, khác API audit.

### Bài tập 26 — Audit retention

Nhóm application muốn giảm audit logs từ 90 xuống 3 ngày để tiết kiệm. Ai nên quyết?

**Đáp án:** Security/compliance/data governance owner theo yêu cầu hợp đồng/pháp lý và risk acceptance; không để app owner tự quyết nếu audit evidence là bắt buộc.

### Bài tập 27 — Local và remote retention

Prometheus local giữ 7 ngày nhưng remote backend giữ 1 năm. Thay local thành 3 ngày có chắc giảm hóa đơn remote lưu 1 năm không?

**Đáp án:** Không. Remote storage retention/billing độc lập; local change có thể giảm local disk nhưng không nhất thiết giảm remote ingest/storage.

### Bài tập 28 — Retention deletion delay

Thay retention 30 xuống 7 ngày nhưng bill chưa giảm ngày hôm sau. Nêu ba nguyên nhân có thể.

**Đáp án:** Block/chunk lifecycle/compaction chưa xóa vật lý; remote/backup/legal hold còn dữ liệu; ingest/index/replication/query charges vẫn phát sinh hoặc pricing có minimum billing.

### Bài tập 29 — Rollup p99

Pod A p99=100ms, Pod B p99=900ms. Lấy average 500ms có là p99 toàn service không?

**Đáp án:** Không. Percentile không cộng trung bình tùy tiện; dùng aggregated histogram distributions/buckets hoặc phương pháp thống kê đúng.

### Bài tập 30 — Query cost

Một query 90 ngày ở step 15s trả 5.000 series. Ước tính số điểm series×step theo phép tính lý thuyết?

**Đáp án:** `5.000×90×86.400/15=2.592.000.000` điểm; backend thực có cache/downsampling/optimization nên data scan có thể khác.

### Bài tập 31 — Quyền truy cập telemetry

Application logs chứa dữ liệu của hai tenants. Người có quyền `kubectl get pods` trong một namespace có tự được quyền query mọi logs/traces SaaS không?

**Đáp án:** Không. Log/trace backend cần authn/authz/tenancy riêng; Kubernetes RBAC không thay thế quyền trên hệ quan sát.

### Bài tập 32 — Chargeback theo label

Backend tính chi phí theo label `team` nhưng developer được tự sửa label. Vì sao attribution có thể sai?

**Đáp án:** Developer có thể gắn nhãn nhóm khác, chuyển bill hoặc làm sai quota. Cần owner mapping và identity đáng tin, admission restrictions hoặc source-of-truth kiểm soát.

### Bài tập 33 — Ingest quota và security logs

Per-tenant log budget bị vượt, Collector drop tất cả records, kể cả SECURITY/ERROR. Có coi là vận hành thành công chỉ vì bill không vượt trần không?

**Đáp án:** Không. Phải ưu tiên critical evidence, alert dropped logs, phân lớp log level/budget và có incident override được kiểm soát.

### Bài tập 34 — Dashboard NoData

Prometheus local có data nhưng Grafana query remote không có data gần đây. Nêu hai khả năng.

**Đáp án:** Remote-write queue backlog/backend throttling hoặc write relabel filter; cũng có thể remote datasource/time range/query label mismatch. Không mặc định Pod ứng dụng chết.

### Bài tập 35 — KSM labels

Sau khi bật tùy chọn xuất tất cả Pod annotations qua kube-state-metrics, series tăng dù HPA không đổi. Nên điều tra gì?

**Đáp án:** Annotation values mới/churn, số labels được tạo, label collisions, metric cardinality theo KSM và sửa allowlist; xem PII trước khi lưu.

### Bài tập 36 — Metrics và legal hold

Policy retention logs là 7 ngày, nhưng một incident đang có yêu cầu legal hold cho một tập audit records. Có thể cứ xóa theo TTL thường không?

**Đáp án:** Không. Phải tuân quy trình legal hold/compliance, có phân quyền và dữ liệu scope chính xác; TTL chung không vượt yêu cầu lưu giữ hợp lệ.

### Bài tập 37 — Giá active series và samples

Hai jobs có cùng 1 triệu samples/ngày nhưng một job tạo 200.000 active series và job kia 10.000 series. Bill có chắc bằng nhau không?

**Đáp án:** Không. Backend có thể tính active series, series churn, index/memory, sample ingestion hoặc storage khác nhau.

### Bài tập 38 — Giảm sample interval không phải luôn đúng

Một alert phát hiện outage trong 1 phút. Team muốn đổi scrape interval 15 giây thành 5 phút để tiết kiệm. Rủi ro?

**Đáp án:** Có thể bỏ lỡ outage/peak ngắn, mất đủ samples cho alert window và detection SLO; cần đánh giá cẩn thận theo tín hiệu.

### Bài tập 39 — So sánh tiết kiệm chi phí

Sau đổi logging, raw bytes giảm 20% nhưng traffic app cũng giảm 30%. Có thể kết luận logging policy đã hiệu quả 20% không?

**Đáp án:** Chưa. Cần normalized bytes/request, workload mix, log levels và billing backend, rồi so sánh baseline có điều chỉnh.

### Bài tập 40 — Tình huống tổng hợp

Sau release, `checkout` đưa `user_id` vào histogram, bật DEBUG logs và tăng số spans/trace. Prometheus OOM, remote-write lag; payments dashboards chậm, audit logs có nguy cơ bị drop. Hãy xây dựng thứ tự xử lý.

**Đáp án gợi ý:** Xác nhận timeline/identity, phân vùng telemetry nguồn gây tải; bảo vệ alerts SLO/audit trước; sửa/rollback instrumentation không có `user_id/raw_path`, giảm DEBUG ở nguồn, định cấu hình sampling và budgets; tránh labeldrop làm collision; quan sát Prometheus head series/churn, remote queues, dropped logs/spans và query latency; kiểm chứng error/latency SLO không NoData, permissions/PII không bị lộ; chỉ sau đó điều chỉnh retention/rollups và bill theo lifecycle; ghi GitOps change/owner/rollback và negative regression tests.

## 18. Checklist thiết kế, triển khai và vận hành

### 18.1. Trước khi instrument một metric

- [ ] Có use case cụ thể: SLO, capacity, saturation, troubleshooting, security.
- [ ] Metric name, type (counter/gauge/histogram), đơn vị và ownership được ghi rõ.
- [ ] Không dùng `request_id`/`trace_id`/`user_id`/email/raw path làm metric label.
- [ ] Nếu đo HTTP, sử dụng route template, method và status dimension được kiểm soát.
- [ ] Tính số label combinations theo targets/Pods/clusters và xác định upper bound hợp lý.
- [ ] Đánh giá histogram buckets có đủ dùng, không có quá nhiều bucket không cần thiết.
- [ ] Kiểm tra thêm Kubernetes target labels có nhân cardinality ngoài dự kiến không.
- [ ] Với metric cấp Pod, có mục đích debug và retention ngắn phù hợp.
- [ ] Với metric cấp service SLO, labels phải ổn định qua Pod replacement/HPA.
- [ ] Có test counter monotonicity, reset/rate và histogram aggregation nếu đổi instrumentation.
- [ ] Có kế hoạch migrate alerts/dashboards trước khi đổi metric name/labels.

### 18.2. Trước khi thay scrape/relabel configurations

- [ ] Biết rõ `relabel_configs`, `metric_relabel_configs` và `write_relabel_configs` áp ở bước nào.
- [ ] Không đặt `labeldrop` nếu chưa chứng minh sẽ không tạo duplicate/collision series.
- [ ] Không drop metric SLO, health, error counters, saturation hoặc security controls quan trọng.
- [ ] Có tests đếm samples/labels với fixtures nhỏ, không flood production.
- [ ] Hiểu `sample_limit`/label limits có thể làm cả scrape fail.
- [ ] Theo dõi target `up`/scrape errors và số samples sau thay đổi.
- [ ] Scrape interval phù hợp alert/evaluation windows và ngưỡng phát hiện sự cố.
- [ ] Recording rules đã được test về semantics và không tạo thêm series vô hạn.
- [ ] Remote-write filters không làm mất long-term alert/dashboard data cần thiết.
- [ ] Thay đổi được version hóa bằng GitOps/Helm/Operator theo nguồn chính thức.

### 18.3. Trước khi thay OTel Collector và trace sampling

- [ ] Đã biết số spans/request, bytes/span, error rate và peak RPS.
- [ ] Head/tail sampling được chọn theo nhu cầu và chi phí thực ở từng hop.
- [ ] Sampling bảo vệ error/slow traces quan trọng nhưng có ngân sách khi error storms.
- [ ] Traces của cùng request được đưa đến điểm quyết định sampling nhất quán.
- [ ] Collector có memory limiter, batch, queue/retry budget và alert dropped spans.
- [ ] Backend/exporter version và OTel schema được kiểm chứng.
- [ ] Không đưa bearer tokens, passwords, raw SQL có PII vào span attributes.
- [ ] Không tự map mọi resource attributes thành metric labels.
- [ ] Có correlation metric→trace→log qua hệ thống được phép.
- [ ] Không dựa traces sampling thấp để tính error ratio SLO nếu chưa hiệu chỉnh đúng.

### 18.4. Trước khi tăng logging

- [ ] Có nhu cầu và owner cụ thể cho DEBUG/TRACE logs.
- [ ] Bật trong scope hẹp, có thời hạn và cơ chế tự hạ log level.
- [ ] Có redaction/filter đối với passwords, tokens, API keys và PII.
- [ ] Không index `request_id`/`trace_id` thành labels/streams high cardinality.
- [ ] Log levels và structured fields có schema ổn định, owner.
- [ ] Có tính bytes/s/GB/day khi traffic peak và storage retention.
- [ ] Runtime log rotation được thiết kế, nhưng không coi là throughput cap.
- [ ] Collector ingestion queue/dropped records được monitor.
- [ ] ERROR/security audit paths có ưu tiên và budget riêng theo policy.
- [ ] Không gửi raw logs/trace payload chứa thông tin nhạy cảm vào CI/public artifacts.

### 18.5. Khi thiết kế retention

- [ ] Retention theo data type và use case, không một số chung cho mọi signal.
- [ ] Raw Pod/container metrics ngắn hạn; service/SLO rollups có thể lâu hơn nếu cần.
- [ ] Logging/tracing success vs error có chính sách khác theo giá trị vận hành.
- [ ] Phân biệt Kubernetes Events với API audit logs và retention của từng nguồn.
- [ ] Retention local Prometheus khác remote backend/backup/snapshot.
- [ ] Có dữ liệu hot/warm/long-term và query resolution phù hợp.
- [ ] Không tính trung bình của p99s để làm p99 aggregate.
- [ ] Có legal hold, data residency, mã hóa và quyền xóa/query đúng policy.
- [ ] Biết thời gian chờ physical deletion/compaction/lifecycle của backend.
- [ ] Đã kiểm tra dashboard/rule hoạt động trên data sau downsample/retention.

### 18.6. Khi lập ngân sách và báo cáo chi phí

- [ ] Có owner cho service/tenant/cluster và mapping identity đáng tin.
- [ ] Có active series, churn và samples/s budgets riêng khi backend hỗ trợ.
- [ ] Logs đo bytes accepted/dropped, indexed fields/streams.
- [ ] Traces đo spans/bytes trước và sau sampling, Collector cost và backend ingestion.
- [ ] Query time/concurrency/series scan có ngân sách và fairness.
- [ ] Có đo egress/replication/cross-region và retention premium.
- [ ] Đơn vị bill thực từ vendor được đối chiếu với metrics kỹ thuật.
- [ ] Không kết luận tiết kiệm từ raw bytes khi bill dựa active series hoặc query CPU.
- [ ] Thay đổi budgets có approval/owner/TTL/rollback.
- [ ] Có alerts khi chạm soft limit và khi hard cap gây data drops.
- [ ] Không dùng tự khai label tenant để chargeback/enforce quota.
- [ ] So sánh kết quả sau triển khai đã điều chỉnh theo traffic/workload mix.

### 18.7. Khi incident observability đang diễn ra

- [ ] Xác nhận context/namespace/datasource/scope trước mọi thao tác.
- [ ] Phân biệt app outage với telemetry pipeline outage.
- [ ] Ghi active series, series churn, samples/s, memory/WAL và remote-write backlog.
- [ ] Kiểm tra service mới deploy hoặc labels/annotations mới phát sinh.
- [ ] Kiểm tra logs bytes, streams, Collector queue và traces spans.
- [ ] Đối chiếu HTTP 429/503 nguồn từ API server, collector, gateway hay vendor.
- [ ] Không chạy series count/query toàn cluster cực nặng khi TSDB đang bão hòa.
- [ ] Không xóa TSDB data/volume hoặc tắt audit để làm ổ đĩa trống.
- [ ] Ưu tiên sửa instrumentation, log level hoặc sampling đúng nguồn.
- [ ] Giữ alerts SLO/ERROR/SECURITY, kiểm chứng không NoData âm thầm.
- [ ] Có owner của service gây tăng tải và platform/observability owners cùng tham gia.
- [ ] Sau mitigation, kiểm tra nhóm khác có thể xem dashboard và truy vấn bình thường.

### 18.8. Khi đưa thay đổi vào production

- [ ] Có Git commit/tag, changelog, test evidence và review theo owner.
- [ ] Có canary theo service/namespace/scrape job trước rollout toàn cluster.
- [ ] Positive test: metric/log/trace cần thiết vẫn có dữ liệu.
- [ ] Negative test: high-cardinality labels không được xuất, debug data vượt scope không được giữ.
- [ ] Alert tests: SLO burn rate, error metrics, infrastructure saturation và NoData behavior.
- [ ] Có kiểm tra security PII/token redaction và quyền query/xuất dữ liệu.
- [ ] Có rollback target đã được phê duyệt, không phải xóa toàn telemetry pipeline.
- [ ] Có giám sát dropped samples/logs/spans và query errors sau rollout.
- [ ] Có dashboard trước/sau về cardinality, retention và cost units.
- [ ] Đã thông báo service owners về sự thay đổi độ phân giải/retention và cách điều tra.
- [ ] Có kế hoạch duy trì chính sách qua HPA, Pod churn và cluster upgrades.

## 19. Tổng kết: telemetry có giới hạn nhưng vẫn đủ để vận hành an toàn

### 19.1. Bảng ghi nhớ theo signal

| Signal | Đơn vị chính để budget | Điều tối ưu đầu tiên | Điều phải bảo vệ |
| --- | --- | --- | --- |
| **Metrics** | Series, churn, samples/s, query work | Labels ở nguồn, targets, scrape/rollups | SLO counters/histograms, alerts |
| **Logs** | Bytes/s, stream/index cardinality, retention | Log level, redaction, fields, sampling | ERROR/security/audit evidence |
| **Traces** | Spans/s, bytes, head/tail sampling, queues | Sampling/attributes, correlation | Error/high-latency traces hữu ích |
| **Events** | Object rate, backend archived bytes | Event collection/aggregation có chọn lọc | Lifecycle/FailedScheduling evidence |
| **Queries** | Returned series, time range, step, CPU/concurrency | Rollups, caching, limits, query scope | Khả năng on-call truy vấn lúc incident |

### 19.2. Năm câu hỏi để kiểm soát một nguồn telemetry

1. **Tín hiệu phục vụ quyết định nào?** Nếu không trả lời được, cần xem lại việc thu thập.
2. **Độ chi tiết nào là vừa đủ?** Route template hoặc service level có thể đủ cho SLO; request ID nằm trong trace/log.
3. **Chi phí phát sinh ở những hop nào?** SDK, Collector, scrape/local TSDB, remote backend, index/query và egress.
4. **Giữ bao lâu và ai được xem?** Phân loại data, retention policy, audit/PII và legal requirements.
5. **Làm sao biết tối ưu không phá observability?** Positive/negative tests, SLO alerts, dropped-data telemetry và baseline cost.

### 19.3. Một thay đổi nhỏ ở label có thể là thay đổi hạ tầng lớn

~~~mermaid
flowchart TD
    CH["Thêm label mới vào metric"] --> CALC["Dự đoán cardinality + churn"]
    CALC --> TEST["Fixture tests + source instrumentation review"]
    TEST --> CANARY["Canary scrape/collector"]
    CANARY --> SIGNAL["Đo active series, samples/s, logs/traces, queries"]
    SIGNAL --> DEC{"SLO và budgets đạt?"}
    DEC -->|Có| PROD["Rollout theo wave + GitOps"]
    DEC -->|Không| FIX["Giảm labels / sửa nguồn / rollback"]
    FIX --> TEST
    PROD --> RET["Retention + billing verification"]
    RET --> REVIEW["Periodic review + incident feedback"]
    REVIEW --> CALC
~~~

Quy trình này cũng áp dụng với log level, trace sampling, retention hay một query/recording rule mới. Chính sách phải là một phần của **vòng đời phát hành ứng dụng**, không chỉ nhiệm vụ của người vận hành Prometheus.

### 19.4. Kết luận

Giới hạn **cardinality, thời hạn lưu và chi phí dữ liệu quan sát** không phải cố thu ít thông tin nhất. Mục tiêu là giữ **đúng dữ liệu, đúng độ phân giải, đúng thời hạn và đúng quyền truy cập** để đội vận hành có thể triển khai, giám sát và khắc phục Kubernetes workloads an toàn.

Với metrics, hãy kiểm soát metric labels và series churn từ nguồn, hiểu classic/native histograms, scrape interval, Prometheus relabel stages và recording rules. Với logs, hãy đo bytes/stream/index cardinality, redaction PII và retention theo mức quan trọng. Với traces, hãy hiểu sampling ở SDK/Collector/backend tác động **khác nhau** đến chi phí và khả năng giữ errors. Với Kubernetes Events và audit, đừng nhầm vòng đời ngắn của Events với nghĩa vụ lưu giữ bằng chứng.

Hệ quan sát là **tài nguyên chia sẻ của cluster**: một tenant có thể làm chậm dashboards/alerts của tenant khác dù CPU và RAM Pod đều nằm trong quota. Vì vậy cần owner, budget, query fairness, admission/identity controls, retention policy, SLO và telemetry của chính collector/backend. Mỗi thay đổi phải có canary, tests, chứng cứ dữ liệu quan trọng không mất, kế hoạch rollback và đối chiếu chi phí thực.

Trong Kubernetes nơi Pods liên tục thay do Deployment, scheduling, HPA và node events, dữ liệu quan sát phải **đủ ổn định để phát hiện sự cố, đủ chi tiết để tìm nguyên nhân, đủ giới hạn để bền vững về vận hành và chi phí**. Đó mới là một nền tảng observability đáng tin cậy theo nguyên tắc trạng thái mong muốn và vận hành an toàn.










