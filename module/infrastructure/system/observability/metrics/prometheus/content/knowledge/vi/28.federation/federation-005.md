# Federation giữa dịch vụ để bổ sung ngữ cảnh giám sát

## 1. Vấn đề: metrics ứng dụng chưa kể hết câu chuyện vận hành

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, chúng ta đã biết cách thu thập metrics dạng chuỗi thời gian qua scrape, service discovery, relabeling; viết PromQL, recording/alerting rules; vận hành TSDB, Grafana và kiểm soát cardinality. Một câu hỏi thường gặp là: **dịch vụ checkout trả HTTP 5xx tăng vì chính ứng dụng, hay vì hạ tầng Kubernetes đang thiếu CPU/bộ nhớ?**

Giả sử có hai hệ thống giám sát riêng:

- **Prometheus ứng dụng** của team Checkout scrape endpoint `/metrics` của dịch vụ: số yêu cầu, tỷ lệ 5xx, độ trễ, kết nối tới database, hàng đợi và lỗi nghiệp vụ.
- **Prometheus hạ tầng** của platform team scrape kube-state-metrics, kubelet/cAdvisor và node exporters: CPU, bộ nhớ, restart, pod phase, requests/limits, node pressure và lịch thay đổi tài nguyên.

Mỗi Prometheus có dữ liệu đúng trong **phạm vi sở hữu** của nó nhưng đứng riêng thì thiếu ngữ cảnh. Để một dashboard hoặc alert của Checkout phân tích **cả QPS/5xx và tài nguyên CPU/pod của chính Checkout**, có thể cấu hình **cross-service federation**: Prometheus ứng dụng *kéo một tập series được chọn* từ Prometheus hạ tầng.

Khi đó, hai nhóm metrics có mặt trong **cùng một PromQL engine/TSDB của Prometheus đích**, cho phép đối chiếu thời gian, đặt các panel cạnh nhau, hoặc viết biểu thức tương quan khi **nhãn định danh được chuẩn hóa**.

> **Nguyên tắc xuyên suốt:** federation cung cấp *ngữ cảnh số liệu liên dịch vụ*. Nó không tự sửa nhãn, không tự hiểu quan hệ service ↔ pod ↔ node, không thay thế tracing và không chứng minh nhân quả chỉ vì hai đường biểu đồ cùng tăng.

### 1.1. Mục tiêu học tập

Sau bài thuộc chương **Federation**, bạn có thể:

1. Phân biệt **cross-service federation** với hierarchical federation, remote write, remote read và truy vấn đa data source.
2. Giải thích vai trò của `/federate`, `match[]`, `honor_labels` và vì sao cần giữ đúng nhãn nguồn.
3. Thiết kế một federation job để đưa **một tập nhỏ metrics hạ tầng đã tổng hợp** vào Prometheus ứng dụng, không nhân bản toàn bộ TSDB.
4. Tạo/kiểm tra recording rules giúp ánh xạ tài nguyên pod sang labels `cluster/namespace/service`, rồi sử dụng chung với metrics ứng dụng.
5. Dùng PromQL để kết hợp ngữ cảnh CPU, bộ nhớ, restart và tỷ lệ lỗi mà không double count hoặc ghép nhầm service.
6. Nhận diện giới hạn **thời gian, staleness, độ phân giải và lưu giữ lịch sử** của federation.
7. Kiểm soát bảo mật, cardinality, kích thước scrape, nhãn HA và tải lên source Prometheus.
8. Thực hành kiểm tra trước/sau với dataset có scope, phân loại lỗi và xây runbook vận hành.

Đây là một bài tự chứa; các tên metric, cluster và hostname trong ví dụ là **giả định dành cho môi trường lab**. Không bật federation hoặc mở Prometheus API ở production ngoài quy trình được phê duyệt.

## 2. Cross-service federation hoạt động như thế nào?

Tài liệu Prometheus chính thức phân biệt hai kiểu sử dụng federation:

- **Hierarchical federation:** Prometheus cấp trên thu thập **metrics đã tổng hợp** từ nhiều Prometheus cấp dưới, ví dụ aggregate per-datacenter để có góc nhìn toàn hệ thống.
- **Cross-service federation:** Prometheus của một dịch vụ thu thập **một số metrics liên quan** từ Prometheus của dịch vụ/hạ tầng khác, để có đủ dữ liệu phân tích và cảnh báo ngay trong cùng server.

Sơ đồ lab:

```mermaid
flowchart LR
    APP["Checkout apps /metrics"] -->|scrape| AP["App Prometheus<br/>Dịch vụ Checkout"]
    K["Kubelet / cAdvisor<br/>kube-state-metrics"] -->|scrape| IP["Infra Prometheus<br/>Platform"]
    IP --> RULE["Recording rules<br/>service-level CPU/memory"]
    RULE --> IP
    AP -->|GET /federate<br/>match selected series| IP
    AP --> PROMQL["PromQL ở app Prometheus"]
    PROMQL --> G["Grafana / Service alerts"]
```

Mũi tên **App Prometheus → Infra Prometheus** là request scrape của **đích** tới **nguồn**. Dữ liệu đi ngược chiều trong HTTP response: từ `/federate` của Infra Prometheus về App Prometheus để ingest. Đây là **pull**, không phải Infra Prometheus chủ động remote write sang App Prometheus.

### 2.1. Các thành phần và trách nhiệm

| Thành phần | Vai trò | Điều không nên hiểu nhầm |
| --- | --- | --- |
| **Prometheus nguồn** | Chứa dữ liệu hạ tầng và công bố `/federate` | Không tự push dữ liệu tới đích |
| **Prometheus đích** | Có `scrape_config` tới nguồn; ingest series được chọn | Không tự lấy mọi lịch sử trong source TSDB |
| **`match[]`** | Chọn tập time series phù hợp tại source | Không phải PromQL aggregation hay SQL JOIN |
| **Recording rules nguồn** | Chuẩn bị số liệu đã tổng hợp, nhãn ổn định | Không tự giải quyết các mối quan hệ service/pod thiếu metadata |
| **`honor_labels: true`** | Giữ nhãn đã có trong exposition từ source khi có xung đột với target labels | Không miễn trừ rủi ro trùng danh tính series |
| **PromQL ở đích** | Truy vấn và kết hợp dữ liệu ứng dụng + hạ tầng đã được ingest | Không được tự động ghép series chỉ vì tên metric “liên quan” |
| **Grafana/alerting rules** | Trực quan hóa và phát cảnh báo theo ngữ cảnh | Correlation trên biểu đồ không xác nhận root cause |

### 2.2. Dữ liệu nào nên đi qua federation?

Ưu tiên:

- Chỉ số service-level đã tổng hợp: CPU cores sử dụng, working set memory, số pods ready/desired theo service.
- Các chỉ số sức khỏe **cần thiết để chẩn đoán dịch vụ**, chẳng hạn restart/pod phase của namespace liên quan.
- Các recording rules có labels thống nhất `cluster/namespace/service` và update cadence rõ.
- Những metrics có cardinality và kích thước exposition đã được ngân sách hóa.

Tránh:

- Toàn bộ raw cAdvisor/container metrics của mọi namespace và node khi chỉ giám sát Checkout.
- Các series gắn `user_id,request_id,trace_id,session_id` hoặc dynamic raw URL.
- Toàn bộ bucket histograms của mọi services, trừ khi có use case bắt buộc và đã kiểm soát cardinality.
- Các metrics hoàn toàn không liên quan tới các câu hỏi vận hành của ứng dụng.

**Một federation tốt đưa “ngữ cảnh vừa đủ” về nơi cần phân tích, không sao chép nguồn dữ liệu một cách vô hạn.**

## 3. Semantics của `/federate`: chọn series hiện tại, không phải chuyển lịch sử

Trên Prometheus nguồn, endpoint:

```http
GET /federate?match[]=<instant-vector-selector>
```

công bố **giá trị hiện tại của những time series được chọn** theo cơ chế của federation. Nó không chạy `query_range`, không trả toàn bộ samples của 30 ngày và không có chức năng backfill toàn bộ lịch sử vào Prometheus đích.

### 3.1. Phải có ít nhất một `match[]`

Các selector hợp lệ:

```text
match[]=up{job="kube-state-metrics"}
match[]={__name__="service:cpu_usage_cores:rate5m",cluster="test-east"}
match[]={__name__=~"service:.*",namespace="checkout"}
```

Mỗi `match[]` phải là **instant vector selector**, ví dụ tên metric hoặc biểu thức chọn dựa trên labels. Nó **không** là một expression tính toán tùy ý.

**Không hợp lệ nếu dùng làm `match[]`:**

```promql
sum by (service) (rate(container_cpu_usage_seconds_total[5m]))
```

Đây là PromQL expression, không phải selector. Muốn kéo giá trị đã tổng hợp, hãy tạo **recording rule trên Prometheus nguồn** và federation bằng tên series do rule tạo.

### 3.2. Nhiều `match[]` là hợp, không phải giao

Nếu request chứa:

```text
match[]={__name__="service:cpu_usage_cores:rate5m",namespace="checkout"}
match[]={__name__="service:memory_working_set_bytes",namespace="checkout"}
```

thì source trả **hợp (union)** của hai tập series match, không yêu cầu một sample phải đồng thời có hai metric names. Nếu selector chồng lặp, danh tính series phải được kiểm tra ở response thực tế; không dùng cách lặp lại match[] như một phép nhân dữ liệu.

### 3.3. Không được lấy dữ liệu cũ bằng federation endpoint

Giả sử infra Prometheus có lịch sử CPU 90 ngày, nhưng hôm nay Checkout mới thêm federation job. Prometheus đích:

- Bắt đầu scrape các **giá trị hiện tại** được source công bố, theo chu kỳ scrape mới.
- Không tự nhận 90 ngày samples trước khi bắt đầu federation.
- Lưu lịch sử mới được ingest theo **retention của Prometheus đích**, độc lập với thời gian giữ dữ liệu trên source.
- Nếu source mất, federation scrape có thể fail và ngữ cảnh ở đích dần stale, dù nguồn khác vẫn đang scrape app.

Nếu cần truy vấn lịch sử đã tồn tại ở nhiều nguồn, cân nhắc query layer (Thanos/Mimir hoặc federated query backend) hay các phương án backfill/chuyển dữ liệu **được hỗ trợ**, không giả định `/federate` làm việc đó.

### 3.4. Độ trễ của hai vòng scrape

Ví dụ:

```text
Tầng exporter → Infra Prometheus: mỗi 15s
Infra recording rule: mỗi 30s
App Prometheus → /federate: mỗi 30s
Grafana refresh: mỗi 30s
```

Giá trị hiển thị ở đích có thể **chậm hơn dữ liệu gốc**, vì đi qua scrape, evaluation, federation scrape và dashboard refresh ở các pha khác nhau. Không cộng đơn giản các interval rồi tuyên bố một SLA cứng: pha lịch, jitter, lỗi scrape, staleness và cache quyết định độ trễ thực.

Nếu cần phát hiện sự cố trong 15 giây, việc dùng recording rule 60 giây và federation scrape 60 giây có thể không đáp ứng. **Thiết kế cadence dựa trên yêu cầu phát hiện, không theo cảm giác “mọi 1 phút là đủ”.**

## 4. Hợp đồng nhãn: điều kiện để kết hợp ngữ cảnh đúng

Trong Prometheus, series được định danh bằng tên metric và **tập labels**. Với federation, không thể chỉ “đặt metrics cạnh nhau” rồi kết luận chúng thuộc cùng service. Một hợp đồng label tối thiểu nên có:

| Label | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `cluster` | `prod-east` | Phân biệt các clusters |
| `namespace` | `checkout` | Phân biệt tên service/pod trong Kubernetes |
| `service` | `checkout-api` | Tên service logic đã chuẩn hóa |
| `environment` | `production` | Scope môi trường nếu có |
| `instance` | `checkout-a:8080` | Target scrape identity; **không mặc định là pod/node** |
| `pod` | `checkout-abc-123` | Định danh pod ở phía hạ tầng |
| `job` | `checkout-api` | Scrape job/metric ownership, không tự bằng service |

Trong nhiều tổ chức, `service` được ánh xạ từ Kubernetes app label, workload metadata hoặc quy chuẩn instrumentation. **Không mặc định kube-state-metrics hay cAdvisor luôn có label `service`**. Cần bổ sung mapping ở source hoặc tạo recording rule có nhãn tương ứng một cách kiểm chứng được.

### 4.1. Vì sao cần `honor_labels: true`?

Một federation scrape có job target tên `federate-infra`, trong khi source trả:

```text
service:cpu_usage_cores:rate5m{
  job="kubernetes-cadvisor",
  cluster="prod-east",
  namespace="checkout",
  service="checkout-api"
}
```

Mặc định scrape Prometheus có thể tự gắn nhãn `job`/`instance` cho target. Khi có **xung đột**, nếu `honor_labels: false`, nhãn nguồn có thể bị đổi thành `exported_job`/`exported_instance`, còn `job`/`instance` lấy từ target federation. Điều này làm dashboard/rule lọc `job="kubernetes-cadvisor"` không còn khớp như kỳ vọng.

Với:

```yaml
honor_labels: true
```

Prometheus đích **giữ nhãn từ exposition của source khi trùng** với nhãn do scrape job định gắn. Đây là cấu hình chính thức được khuyến nghị cho federation.

**Giới hạn:** `honor_labels` không tự bảo đảm duy nhất labels, không chọn HA leader và không sửa xung đột semantics giữa hai exporters. Các `external_labels` có quy tắc riêng khi giao tiếp hệ thống khác; **đừng suy từ local PromQL rằng mọi external label đã luôn có mặt trong mọi dữ liệu federation** — hãy kiểm tra raw exposition và series ở đích.

### 4.2. Nhãn `instance` của nguồn và target federation

Target federation có thể là:

```text
infra-prometheus.monitoring.svc:9090
```

nhưng từng series có thể đại diện cho:

```text
node-01:9100
pod checkout-abc-123
service checkout-api
```

Nếu mất nhãn nguồn và chỉ còn `instance="infra-prometheus.monitoring.svc:9090"`, bạn không còn biết sample thuộc instance nào — nhất là với raw per-instance metrics. Bởi vậy nên **giữ nhãn nguồn có ý nghĩa và chỉ thêm metadata về tuyến federation bằng một nhãn riêng khi thực sự cần**.

### 4.3. Tên nhãn giống nhau nhưng ý nghĩa khác nhau

Ví dụ:

```text
Application metric:
  http_requests_total{service="checkout-api",instance="app-a:8080"}

Infrastructure metric:
  container_cpu_usage_seconds_total{pod="checkout-abc-123",instance="node-a:10250"}
```

Không thể join hai metric này bằng `on(instance)`: cùng tên label nhưng bên trái là app endpoint, bên phải là kubelet target. Cần ánh xạ **pod ↔ service** (và cluster/namespace) trước, hoặc dùng cơ chế phân tích khác.

### 4.4. Giữ ranh giới cluster, không “gộp cho đơn giản”

Nếu cả cluster A và cluster B đều có `namespace="checkout"` và `service="checkout-api"`, một biểu thức:

```promql
sum by (service) (service:cpu_usage_cores:rate5m)
```

sẽ cộng cả hai clusters, có thể đúng cho tổng toàn công ty nhưng **sai nếu panel mang tên “CPU checkout production east”**. Khi cần điều tra từng cluster, dùng:

```promql
sum by (cluster, namespace, service) (
  service:cpu_usage_cores:rate5m
)
```

**Cardinality thấp không quan trọng bằng giữ đúng identity**. Giảm series bằng cách bỏ label phân biệt hai quần thể thật có thể tạo số liệu không đáng tin.

## 5. Cấu hình federation có chọn lọc cho dịch vụ Checkout

Giả định có:

```text
App Prometheus:   app-prometheus.checkout.svc:9090
Infra Prometheus: infra-prometheus.monitoring.svc:9090
Cluster:          test-east
Namespace:        checkout
Service:          checkout-api
Environment:      staging
```

Trên Infra Prometheus, hai recording rules đã được kiểm tra tồn tại:

```text
service:cpu_usage_cores:rate5m{
  cluster="test-east",namespace="checkout",service="checkout-api"
}

service:memory_working_set_bytes{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

Đây là **tên recording rules minh họa do bài học định nghĩa**, không phải metric được kubelet, cAdvisor hay Prometheus phát sẵn. Cách tạo chúng sẽ được làm rõ ở mục 6.

### 5.1. Cấu hình ở Prometheus đích

Trong `scrape_configs` của **App Prometheus**:

```yaml
scrape_configs:
  - job_name: federation-infra-checkout
    metrics_path: /federate
    honor_labels: true
    scrape_interval: 30s
    scrape_timeout: 10s

    params:
      'match[]':
        - '{__name__="service:cpu_usage_cores:rate5m",cluster="test-east",namespace="checkout",service="checkout-api"}'
        - '{__name__="service:memory_working_set_bytes",cluster="test-east",namespace="checkout",service="checkout-api"}'

    static_configs:
      - targets:
          - infra-prometheus.monitoring.svc:9090

    sample_limit: 10000
```

**Giải thích từng lựa chọn:**

| Cấu hình | Tác dụng | Rủi ro nếu sai |
| --- | --- | --- |
| `job_name` | Đặt tên scrape job để quản lý Targets và metrics scrape | Nhầm với nhãn `job` nguồn nếu không dùng `honor_labels` |
| `metrics_path: /federate` | Đọc endpoint federation thay vì `/metrics` của chính Prometheus nguồn | Nếu dùng `/metrics` sẽ chỉ scrape metrics nội bộ của server |
| `honor_labels: true` | Ưu tiên nhãn từ các series nguồn khi xảy ra conflict | Mất/đổi nhãn nguồn nếu tắt |
| `scrape_interval: 30s` | Chu kỳ kéo dữ liệu ngữ cảnh | Quá thưa làm chậm phát hiện; quá dày gây tải |
| `scrape_timeout: 10s` | Hạn thời gian scrape | Quá ngắn khiến federation target DOWN khi nguồn bận |
| `params.match[]` | Chỉ nhận 2 metric families, đúng cluster/namespace/service | Selector rộng có thể kéo rất nhiều series |
| `static_configs.targets` | Chỉ rõ source endpoint | Nhầm service/tenant/cluster dẫn tới dữ liệu sai |
| `sample_limit` | Bảo vệ số samples nhận cho một scrape | Vượt ngưỡng làm **toàn bộ scrape thất bại**, không chỉ bỏ mẫu dư |

**Không coi `sample_limit` là cơ chế chọn “10.000 series ưu tiên nhất”.** Nó là một ngưỡng bảo vệ; nếu thực tế vượt, scrape bị lỗi theo semantics Prometheus. Bộ lọc chính vẫn phải là `match[]`, recording rules nguồn và các lựa chọn instrumentation hợp lý.

### 5.2. Kiểm tra trực tiếp endpoint nguồn trước khi cấu hình

Trên **máy có quyền đọc Infra Prometheus**, thử:

```bash
curl -fsS -G \
  'http://infra-prometheus.monitoring.svc:9090/federate' \
  --data-urlencode 'match[]={__name__="service:cpu_usage_cores:rate5m",cluster="test-east",namespace="checkout",service="checkout-api"}' \
  --data-urlencode 'match[]={__name__="service:memory_working_set_bytes",cluster="test-east",namespace="checkout",service="checkout-api"}'
```

Đây là thao tác **đọc** dữ liệu. Trong môi trường thực tế, Prometheus có thể dùng HTTPS, mTLS, reverse proxy và authorization; **không vượt qua chính sách mạng/xác thực** chỉ để chạy lab. Nếu metric không tồn tại, response có thể không chứa series kỳ vọng; kiểm tra rule và labels trên nguồn trước khi sửa scrape job đích.

### 5.3. Một `match[]` phải là selector, không phải function

Sai:

```yaml
params:
  'match[]':
    - 'sum by (service) (rate(container_cpu_usage_seconds_total[5m]))'
```

Đúng:

```yaml
params:
  'match[]':
    - '{__name__="service:cpu_usage_cores:rate5m",service="checkout-api"}'
```

Muốn tính `sum(rate(...))`, thực hiện **trước** bằng recording rule trên Prometheus nguồn, sau đó chọn tên kết quả bằng federation.

### 5.4. Thêm mã nhận dạng tuyến federation khi cần

Nếu cần điều tra sample đến từ nguồn nào, có thể thêm một target label riêng qua `static_configs.labels`:

```yaml
static_configs:
  - targets: ['infra-prometheus.monitoring.svc:9090']
    labels:
      federation_source: infra-prom-test-east
```

Với `honor_labels: true`, nếu source đã có nhãn `federation_source`, nhãn nguồn được ưu tiên khi xung đột; phải kiểm tra thực tế. Nhãn này chỉ hữu ích cho tracing nguồn scrape, **không được thay thế `cluster/namespace/service` làm danh tính nghiệp vụ**.

Để tránh cardinality mới, nhãn `federation_source` phải là giá trị ổn định (ví dụ tên upstream), không dùng timestamp/request ID.

### 5.5. Xác minh config bằng công cụ chính thức

Trong môi trường có file cấu hình và `promtool` phù hợp với version:

```bash
promtool check config prometheus.yml
```

Đây là **lệnh ví dụ để platform owner chạy trên bản cấu hình staging**, không phải thao tác đã thực hiện trong bài học. Validation cú pháp PASS chưa chứng minh endpoint mạng hoạt động hoặc biểu thức `match[]` trả đúng samples; vẫn phải kiểm tra Targets và dữ liệu readback.

## 6. Tạo recording rules nguồn để biến metrics hạ tầng thành ngữ cảnh dịch vụ

Federation hiệu quả khi nguồn xuất **số liệu gọn và có nghĩa với dịch vụ đích**, thay vì buộc App Prometheus làm lại mọi phép join pod–container–service. Recording rules giúp ổn định tên metric và giảm lượng dữ liệu phải chuyển.

### 6.1. Phương án A: dữ liệu nguồn đã có label `service`

Nếu cAdvisor/kubelet metrics đã được enrich với `cluster,namespace,service` một cách đáng tin, có thể định nghĩa:

```yaml
groups:
  - name: service-resource-context
    interval: 30s
    rules:
      - record: service:cpu_usage_cores:rate5m
        expr: |
          sum by (cluster, namespace, service) (
            rate(
              container_cpu_usage_seconds_total{
                container!="",
                container!="POD",
                image!=""
              }[5m]
            )
          )

      - record: service:memory_working_set_bytes
        expr: |
          sum by (cluster, namespace, service) (
            container_memory_working_set_bytes{
              container!="",
              container!="POD",
              image!=""
            }
          )
```

**Điều kiện:** cả hai metrics **thực sự** mang các nhãn `cluster,namespace,service`; bộ lọc container/image phù hợp với exporter và việc loại container infra. Nếu metric không có `service`, `sum by(service)` **không tự suy ra tên dịch vụ**; có thể tạo series thiếu nhãn service hoặc gộp không đúng.

**Ý nghĩa đơn vị:**

- `rate(container_cpu_usage_seconds_total[5m])` là **CPU-seconds/second**, thường hiểu tương đương **CPU cores** được sử dụng trung bình trong 5 phút.
- `container_memory_working_set_bytes` là **bytes**, không phải phần trăm bộ nhớ. Không chia cho CPU request hoặc memory limit mà chưa chuẩn hóa đúng nhãn và đơn vị.

Đặt tên recording rule theo quy ước tổ chức và ghi rõ phương pháp tổng hợp: nếu có multiple app containers, sidecars hoặc init containers thì phép cộng cần định nghĩa rõ cái gì được tính vào resource usage của service.

### 6.2. Phương án B: dùng metadata pod → service để ánh xạ

Trong Kubernetes, cAdvisor thường có `namespace,pod,container` nhưng **không có sẵn service label**. Nếu kube-state-metrics được cấu hình xuất nhãn `label_app` từ pod labels, ta có thể enrich với vector matching rồi nhóm lại.

Giả sử labels:

```text
container_cpu_usage_seconds_total{
  cluster="test-east", namespace="checkout",
  pod="checkout-abc-123", container="app"
}

kube_pod_labels{
  cluster="test-east", namespace="checkout",
  pod="checkout-abc-123", label_app="checkout-api"
} 1
```

Với **mỗi pod có đúng một metadata series hợp lệ** cho mapping đang dùng, một recording rule minh họa:

```yaml
groups:
  - name: service-pod-resource-context
    interval: 30s
    rules:
      - record: service:cpu_usage_cores:rate5m
        expr: |
          sum by (cluster, namespace, service) (
            label_replace(
              (
                sum by (cluster, namespace, pod) (
                  rate(
                    container_cpu_usage_seconds_total{
                      container!="",container!="POD",image!=""
                    }[5m]
                  )
                )
                * on (cluster, namespace, pod) group_left (label_app)
                  max by (cluster, namespace, pod, label_app) (
                    kube_pod_labels{label_app!=""} == 1
                  )
              ),
              "service", "$1", "label_app", "(.+)"
            )
          )
```

**Giải thích:**

1. `rate()` tính tốc độ CPU counter trước khi cộng.
2. `sum by(cluster,namespace,pod)` tạo một series CPU mỗi pod.
3. `kube_pod_labels` là metadata gauge có giá trị 1, với `label_app` được bật qua cấu hình kube-state-metrics tương ứng.
4. `* on(cluster,namespace,pod) group_left(label_app)` gắn metadata vào phía có CPU pod khi RHS là **duy nhất theo keys**.
5. `label_replace(...,"service","$1","label_app","(.+)")` tạo nhãn `service` từ `label_app`.
6. `sum by(cluster,namespace,service)` tổng CPU nhiều pods thành một series ngữ cảnh cho mỗi service.

**Cảnh báo quan trọng:** đây là **mô hình lab**, không phải biểu thức dùng được nguyên văn ở mọi cluster. Một số nơi dùng `label_app_kubernetes_io_name`, `workload` hay `deployment`; kube-state-metrics thường không expose tất cả Kubernetes labels nếu chưa được cấu hình allowlist. Nếu metric từ cAdvisor thiếu `cluster`, join sẽ **không match** cho tới khi bổ sung label đúng. Nếu metadata nhiều series trên một pod sau HA scrape hoặc nhiều nguồn, có thể gặp lỗi **many-to-many**. Phải kiểm tra thực tế ở Prometheus nguồn trước khi tạo rule.

### 6.3. Kiểm tra tính duy nhất của ánh xạ pod → service

Trước khi dùng `group_left`, kiểm tra metadata về **số mapping trên mỗi pod**:

```promql
count by (cluster, namespace, pod) (
  kube_pod_labels{label_app!=""}
)
```

Kỳ vọng mỗi pod cần join có đúng **một mapping hợp lệ**. Nếu có count lớn hơn 1, phải xác định duplicate scrape/metadata chồng lặp hoặc labels chưa đủ. Nếu count bằng 0/series thiếu, pod không có mapping; join sẽ loại series CPU của pod đó khỏi kết quả.

**Không chọn `group_left` để “xử lý” RHS trùng lặp một cách thần kỳ**. Nó yêu cầu phía “one” duy nhất trên join keys; nếu không, Prometheus có thể trả lỗi many-to-many. Phải sửa ownership/labels và pre-aggregation để đưa metadata về đúng danh tính.

### 6.4. Vì sao nên làm mapping ở source?

- Infra team sở hữu cấu trúc pod/container/namespace và có khả năng xác minh metadata thực tế.
- Recording rule nguồn chuyển nhiều raw series thành một số ít series service-level.
- Federation job đích chỉ cần `match[]` theo service thay vì kéo cả raw cAdvisor + kube-state-metrics.
- Rủi ro join sai được phát hiện tại nguồn trước khi ảnh hưởng dashboard/alert liên dịch vụ.
- Tên record/labels ổn định là một **hợp đồng API metrics nội bộ** cho nhiều service consumers.

**Đánh đổi:** recording rules cũng tiêu tốn CPU, sample budget và ghi thêm series. Nếu lạm dụng một rule per service/per label combination, cardinality vẫn tăng. Quyết định nên dựa trên số consumers và nhu cầu thực.

### 6.5. Không áp dụng recording rule sai với native histograms

Tính toán CPU/memory minh họa dùng float samples. Nếu federation cả **native histograms**, cấu hình scrape/protocol và PromQL phải hỗ trợ kiểu sample tương ứng; không giả định một biểu thức arithmetic đơn giản với cả float và histogram luôn cho kết quả. Bản Prometheus hiện hành yêu cầu cấu hình `scrape_native_histograms: true` và protobuf để federation native histograms. Chỉ bật khi source/đích và test case thực sự cần.

## 7. Đặt metrics liên dịch vụ cạnh nhau trong Grafana và PromQL

Sau khi federation thành công, App Prometheus có cả hai nhóm:

**Nhóm A — metrics do ứng dụng scrape trực tiếp:**

```text
http_requests_total{
  cluster="test-east",
  namespace="checkout",
  service="checkout-api",
  instance="checkout-a:8080",
  code="200"
}
```

**Nhóm B — metrics ngữ cảnh từ Infra Prometheus:**

```text
service:cpu_usage_cores:rate5m{
  cluster="test-east",
  namespace="checkout",
  service="checkout-api"
}

service:memory_working_set_bytes{
  cluster="test-east",
  namespace="checkout",
  service="checkout-api"
}
```

Tất cả tên metric và nhãn trong ví dụ là **hợp đồng giả định của lab**; không có các metrics này nếu instrumentation và recording rules chưa được cấu hình tương ứng.

### 7.1. Panel 1 — QPS ứng dụng

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{
    cluster="test-east",
    namespace="checkout",
    service="checkout-api"
  }[5m])
)
```

Đơn vị: **requests/second**. Với counter, tính `rate()` cho từng series trước khi tổng hợp để giữ semantics xử lý resets.

### 7.2. Panel 2 — Tỷ lệ lỗi HTTP 5xx

```promql
100 *
sum by (cluster, namespace, service) (
  rate(http_requests_total{
    cluster="test-east",namespace="checkout",service="checkout-api",
    code=~"5.."
  }[5m])
)
/
sum by (cluster, namespace, service) (
  rate(http_requests_total{
    cluster="test-east",namespace="checkout",service="checkout-api"
  }[5m])
)
```

Đơn vị là **% trong thang 0–100** vì query nhân 100; đừng chọn unit `percent (0–1)` trong Grafana. Nếu metric dùng label `status` thay vì `code`, đổi selector theo schema thật. Khi **không có traffic**, mẫu số có thể bằng 0, cho ra NaN/Inf hoặc rỗng; không coi “không có traffic” là “0% lỗi” theo mặc định.

### 7.3. Panel 3 — CPU hạ tầng phục vụ Checkout

```promql
service:cpu_usage_cores:rate5m{
  cluster="test-east",
  namespace="checkout",
  service="checkout-api"
}
```

Đơn vị là **cores sử dụng trung bình trong 5 phút** theo phương pháp recording rule. Không dùng `rate()` thêm lần nữa trên metric này: nó **đã là tốc độ** của counter CPU, được ghi lại theo mỗi chu kỳ rule.

### 7.4. Panel 4 — Working set memory

```promql
service:memory_working_set_bytes{
  cluster="test-east",
  namespace="checkout",
  service="checkout-api"
}
```

Đơn vị là **bytes**. Nếu muốn hiển thị GiB, cấu hình unit trong Grafana hoặc chia cho `1024^3` với giải thích rõ. Không dùng nhãn tên metric như bằng chứng chắc chắn đây là memory RSS, working set, requested hay limited — mỗi metric có semantics khác nhau.

### 7.5. Đọc biểu đồ để phát hiện tương quan

Ví dụ sự kiện mô phỏng:

| Thời điểm | QPS checkout | HTTP 5xx | CPU cores | Memory working set | Giả thuyết |
| --- | ---: | ---: | ---: | ---: | --- |
| 10:00 | 450/s | 0,2% | 1,3 | 1,1 GiB | Bình thường |
| 10:05 | 950/s | 0,5% | 2,5 | 1,4 GiB | Tải tăng |
| 10:10 | 970/s | 8% | 3,9 | 1,7 GiB | Có thể CPU pressure hoặc lỗi upstream |
| 10:15 | 400/s | 12% | 1,0 | 1,5 GiB | Traffic giảm hoặc lỗi làm request thất bại |

Đây là **số giả lập**, không phải kết quả một hệ thống thật. Tương quan ở 10:10 **không chứng minh** CPU gây lỗi 5xx: có thể upstream dependency chậm khiến timeout/retries, hoặc request đột biến cùng lúc gây cả CPU tăng và 5xx. Cần đối chiếu saturation, throttling, logs, traces, deploy events và dependency metrics trước khi kết luận.

### 7.6. Tỷ lệ CPU trên mỗi request — cần hiểu đơn vị

Khi muốn ước lượng “mức CPU cần cho một request”, có thể dùng:

```promql
service:cpu_usage_cores:rate5m{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
/
on (cluster, namespace, service)
sum by (cluster, namespace, service) (
  rate(http_requests_total{
    cluster="test-east",namespace="checkout",service="checkout-api"
  }[5m])
)
```

Tử số là CPU-seconds/second, mẫu số là requests/second. Kết quả có thể hiểu gần như **CPU-seconds/request** trong cùng cửa sổ quan sát.

**Giới hạn rất quan trọng:**

- Nếu QPS bằng 0, phép chia không có nghĩa nghiệp vụ; phải xử lý no-traffic riêng.
- CPU metric đã được **record với window 5m** và HTTP rate cũng dùng 5m — cần kiểm tra thời gian cập nhật và lag federation trước khi so.
- CPU có thể gồm idle background work, sidecars hoặc batch jobs nên không nhất thiết tương ứng trực tiếp với mỗi request.
- Nếu hai bên có nhãn `service` trùng nhưng khác cluster/namespace mà `on(service)`, kết quả có thể ghép sai. Dùng đầy đủ `cluster,namespace,service`.
- Nếu một bên có **nhiều series cho cùng key**, phép toán có thể báo many-to-many hoặc tạo kết quả ngoài dự kiến. Cần chuẩn hóa aggregation trước.

Chỉ dùng chỉ số này như **tham khảo xu hướng hiệu suất**, không mặc định là tiêu chuẩn phân bổ billing hoặc SLO khi chưa có phương pháp đo được phê duyệt.

## 8. Alert ngữ cảnh: kết hợp tín hiệu mà không chặn mất cảnh báo

Cross-service federation còn hữu ích trong recording/alerting rules: ví dụ khi tỷ lệ lỗi HTTP cao và CPU đang sát mức tải thường gặp, on-call nhìn thấy ngữ cảnh cùng nơi.

### 8.1. Một biểu thức có điều kiện CPU

Với các giả định của lab:

```promql
(
  sum by (cluster, namespace, service) (
    rate(http_requests_total{
      cluster="test-east",namespace="checkout",service="checkout-api",
      code=~"5.."
    }[5m])
  )
  /
  sum by (cluster, namespace, service) (
    rate(http_requests_total{
      cluster="test-east",namespace="checkout",service="checkout-api"
    }[5m])
  )
) > 0.05
and on (cluster, namespace, service)
(
  service:cpu_usage_cores:rate5m{
    cluster="test-east",namespace="checkout",service="checkout-api"
  } > 2
)
```

Nó chỉ trả series thỏa **cả hai điều kiện**: tỷ lệ lỗi 5xx cao hơn 5% và CPU hơn 2 cores. Điều kiện CPU là một **tín hiệu ngữ cảnh**, không phải bằng chứng lỗi do CPU.

### 8.2. Bẫy alert phụ thuộc federation

Nếu federation target DOWN hoặc series CPU thiếu, toán tử `and` có thể trả **vector rỗng**, làm alert kép **không nổ** dù HTTP 5xx thực sự cao. Đây là một lỗi vận hành nghiêm trọng nếu bạn dùng điều kiện hạ tầng như cổng bắt buộc cho alert P0.

**Thiết kế tốt hơn:**

1. Giữ **alert độc lập cho tỷ lệ lỗi/availability của dịch vụ**, không phụ thuộc dữ liệu từ Prometheus khác.
2. Có **alert riêng cho federation scrape thất bại hoặc ngữ cảnh stale**.
3. Dùng alert kết hợp CPU như một **tín hiệu chẩn đoán bổ sung** hoặc cảnh báo có độ ưu tiên riêng.
4. Trong notification, đính kèm dashboard/runbook links để người trực xem cả QPS/CPU/Memory thay vì cố biểu diễn mọi nguyên nhân bằng một điều kiện PromQL.

Ví dụ alert source-of-truth độc lập:

```yaml
groups:
  - name: checkout-service
    rules:
      - alert: CheckoutHigh5xxRatio
        expr: |
          (
            sum by (cluster, namespace, service) (
              rate(http_requests_total{
                service="checkout-api", code=~"5.."
              }[5m])
            )
            /
            sum by (cluster, namespace, service) (
              rate(http_requests_total{service="checkout-api"}[5m])
            )
          ) > 0.05
        for: 10m
        labels:
          severity: page
        annotations:
          summary: "Tỷ lệ lỗi checkout cao"
```

Ngưỡng 5%, `for: 10m` và `severity: page` **chỉ là ví dụ**; production phải tuân SLO, lưu lượng tối thiểu, error budget và chính sách cảnh báo thực tế. Nếu một series không có 5xx counter được export khi chưa từng xảy ra 5xx, tử số có thể vắng và alert không có kết quả; instrumentation cần khởi tạo các series phù hợp hoặc query/recording rules phải được thiết kế để xử lý điều kiện này.

### 8.3. Alert federation scrape bị lỗi

App Prometheus tự tạo `up` cho target federation:

```promql
up{job="federation-infra-checkout"} == 0
```

Lưu ý:

- `up=0` cho biết **lần scrape endpoint federation thất bại**, không phải tất cả targets trong source Prometheus đã chết.
- `up=1` cho biết HTTP scrape thành công; **không chứng minh** `match[]` đã match đủ metrics cần thiết.
- Nếu scrape job/target bị xóa khỏi cấu hình, series `up` có thể **biến mất**, không bằng 0. Để phát hiện cấu hình mất target, cần danh sách expected targets hoặc alert `absent(...)` với phạm vi phù hợp.
- Alert ngữ cảnh có thể bị ảnh hưởng bởi nguồn metric thiếu dù federation target vẫn UP; cần kiểm tra các recording rule series cụ thể.

### 8.4. Phân biệt lỗi ứng dụng và lỗi mất ngữ cảnh

| Tình huống | App QPS/5xx | Infra context ở App Prom | Kết luận |
| --- | --- | --- | --- |
| App còn chạy, federation khỏe | Có | Có | Có thể điều tra tương quan |
| App lỗi, federation khỏe | 5xx cao | Có | Alert app phải nổ độc lập |
| App lỗi, federation lỗi | 5xx cao | Không có | **Vẫn phải alert app**, đồng thời báo thiếu ngữ cảnh |
| App khỏe, federation lỗi | Có | Không có | Không được kết luận “CPU = 0” |
| App mất scrape | Có thể mất | Có hoặc không | Cần alert app scrape/target/desired replicas |
| Source recording rule dừng xuất | Có | Một metric thiếu | `up` federation vẫn có thể bằng 1; kiểm tra series cụ thể |

## 9. Federation không làm ngữ cảnh trở nên “đồng bộ tuyệt đối”

### 9.1. Hai thời điểm quan trọng

Giả sử ứng dụng ghi sample HTTP:

```text
10:02:15 — http_requests_total từ app scrape
```

Trong khi hạ tầng ghi record:

```text
10:02:00 — service:cpu_usage_cores:rate5m tại infra
```

App Prometheus federation scrape ở:

```text
10:02:30 — lấy giá trị CPU đã có ở infra
```

Khi dashboard đánh giá tại 10:02:30, hai tín hiệu có thể đại diện cho **các cửa sổ và mốc thu thập khác nhau**. Đây là hiện tượng bình thường của các hệ thống scrape độc lập.

### 9.2. `honor_timestamps` và timestamp nguồn

Theo cấu hình Prometheus, `honor_timestamps` mặc định là `true`: khi scraped data có timestamps tường minh, Prometheus sẽ tôn trọng timestamp được xuất. Federation có cơ chế expose giá trị kèm timestamp nguồn; việc giữ timestamp ảnh hưởng cách các samples xếp trên đồ thị và cách PromQL chọn lookback.

Không mặc định đặt `honor_timestamps: false` để “ép mọi series có thời điểm hiện tại” — làm vậy có thể che mất độ trễ upstream, và cần được kiểm chứng semantics trước khi triển khai.

**Thực hành:** so timestamp thực sự trên source và đích bằng PromQL/HTTP API; không suy độ mới dữ liệu từ thời điểm hoàn thành HTTP scrape một mình.

### 9.3. Xác định mức độ trễ với `timestamp()`

Trên App Prometheus:

```promql
time()
-
timestamp(
  service:cpu_usage_cores:rate5m{
    cluster="test-east",namespace="checkout",service="checkout-api"
  }
)
```

Kết quả là **số giây giữa thời điểm đánh giá và timestamp của sample được chọn**. Nó không trực tiếp là độ trễ network hoặc tổng lag của pipeline, bởi sample có thể là kết quả của recording rule với window 5 phút, và PromQL instant selectors có lookback.

Nếu vector rỗng, phép trừ cũng có thể rỗng; **không coi thiếu series là độ trễ bằng 0**.

### 9.4. Federation của rate khác federation của raw counter

Hai lựa chọn:

1. Federate raw counter rồi tính `rate(...[5m])` trên App Prometheus.
2. Trên Infra Prometheus tạo recording rule `service:cpu_usage_cores:rate5m` rồi federate kết quả đã tính.

**Ưu điểm của cách 2:** ít series, giảm dữ liệu truyền và giữ hợp đồng service-level. **Giới hạn:** sample chỉ phản ánh **cửa sổ 5 phút cố định do source rule chọn**, không thể “tính lại CPU rate[30s]” từ một recording rule đã lưu giá trị rate. Nếu cần phân tích chi tiết theo pod hoặc window khác, truy vấn source infra trực tiếp với quyền thích hợp.

### 9.5. Staleness và sự biến mất của series

Khi source Prometheus không còn series phù hợp (pod biến mất, rule bị đổi, source scrape lỗi), endpoint `/federate` có thể không xuất series đó tại các scrape tiếp theo. Ở App Prometheus, series có thể trở nên **stale** theo semantics scrape/PromQL, thay vì có một giá trị số 0.

Phân biệt:

- **Giá trị 0:** metric có sample và giá trị bằng 0 thật.
- **Không có series:** source chưa từng xuất, mất scrape, selector sai, label thay đổi hoặc series stale.
- **Sample cũ trong lookback:** instant query có thể trả sample có timestamp gần hiện tại dù chưa có sample mới.

Đừng dùng `or vector(0)` bừa bãi để biến mọi lỗi federation thành “CPU bằng 0”; điều đó có thể khiến dashboard/alert vận hành sai.

## 10. Chọn đúng kiến trúc: federation hay một phương án khác?

Cross-service federation chỉ là **một lựa chọn**. Trước khi cấu hình, xác định nhu cầu thực:

| Nhu cầu | Cách tiếp cận có thể phù hợp | Đánh đổi cần đánh giá |
| --- | --- | --- |
| App Prometheus cần thêm vài metrics infra để alert và query cục bộ | **Cross-service federation** từ Infra Prometheus | Dễ cấu hình, nhưng copy selected current series; tạo phụ thuộc scrape |
| Tổng hợp cấp toàn công ty từ nhiều clusters | **Hierarchical federation** các recording rules được tổng hợp | Cần giữ cluster labels và budget series; không tự có lịch sử thô |
| Lưu metrics 180 ngày ở backend tập trung | **Remote write** tới long-term storage | Có write queue/lag, retention và query layer riêng |
| PromQL kết hợp nhiều Prometheus mà không ingest lại bằng scrape | **Multi-source query layer** như Thanos Querier hoặc backend tương thích | Cần cấu hình StoreAPIs/HA dedup/tenancy, latency và partial results |
| Chỉ đặt hai đồ thị cạnh nhau | **Hai Grafana data sources** | Không bắt buộc copy series, nhưng không có một PromQL engine chung để join trực tiếp |
| Muốn scrape trực tiếp target Kubernetes từ App Prometheus | **Thêm scrape job/service discovery** | Có thể tăng số scrape trên exporter và trùng dữ liệu giữa các Prometheus |
| Truy vấn dữ liệu lịch sử từ backend hỗ trợ remote read | **Remote read**, khi kiến trúc/phiên bản hỗ trợ | Khác giao thức federation; không phải mọi remote-write receiver hỗ trợ remote read |

### 10.1. Federation không phải remote write

```text
Federation:
    Prometheus đích ──GET /federate──> Prometheus nguồn
    (pull selected current time series)

Remote write:
    Prometheus sender ──POST write protocol──> Remote receiver
    (push samples từ WAL/queue, retention backend độc lập)
```

Mục tiêu, quyền quản lý, semantics lag, tính đầy đủ lịch sử và cost của hai cách khác nhau. Nếu câu hỏi là “Prometheus Checkout cần context CPU của checkout hiện tại”, federation thường rõ ràng. Nếu câu hỏi là “lưu mọi metrics của 100 clusters trong 365 ngày”, federation **không nên được coi là bản sao lưu mặc định**.

### 10.2. Federation không phải distributed PromQL query

Khi App Prometheus scrape từ Infra Prometheus, dữ liệu được **ingest lại** vào TSDB của App Prometheus. PromQL ở App Prometheus chỉ biết các series đã có ở đó.

Ngược lại, Thanos Querier hoặc một backend nhiều nguồn có thể thực thi query bằng cách đọc nhiều StoreAPI/instances mà **không yêu cầu scrape bản sao metric vào một local TSDB đích**. Cần đánh giá HA dedup, query completeness và auth của query layer ấy.

### 10.3. Grafana có thể ghép panel, nhưng không tự làm vector matching liên nguồn

Grafana có thể tạo panel A từ data source Infra và panel B từ data source App. Một số transformations có thể ghép bảng/timeseries ở **tầng visualization**, nhưng điều đó không đồng nghĩa PromQL:

```promql
app_metric / on(cluster,namespace,service) infra_metric
```

được thực thi trực tiếp giữa hai Prometheus độc lập. Muốn biểu thức nhị phân PromQL nằm trong **một engine**, cần đưa hai bên vào cùng nguồn truy vấn theo kiến trúc thích hợp: federation, recording rules từ một nguồn chung hoặc query layer.

### 10.4. Một cây federation không phải mesh mọi dịch vụ

Nếu mỗi service federation toàn bộ metrics của mọi service khác, hệ thống có thể trở thành một **mesh** phức tạp:

```text
checkout ↔ payments ↔ inventory ↔ gateway ↔ checkout
```

Rủi ro:

- Vòng lặp ingestion hoặc cùng một series được sao chép nhiều lần dưới labels khác nhau.
- Nhãn `job/instance` bị đổi qua nhiều lớp.
- Độ trễ/staleness và freshness khó giải thích.
- Cardinality và mạng nhân lên.
- Mất một source ảnh hưởng nhiều dashboards/alerts liên dịch vụ.

**Hướng tốt hơn:** định nghĩa rõ **nguồn sở hữu** của metric, quyết định **đích nào cần ngữ cảnh nào**, giữ đồ thị phụ thuộc không vòng lặp và chỉ federation subset được phê duyệt. Nếu cần mọi team truy vấn mọi metric, cân nhắc query layer tập trung có governance phù hợp.

## 11. Trùng lặp series và HA khi federation nhiều Prometheus

Federation không có nghĩa Prometheus tự khử trùng lặp các series từ hai nguồn HA. Mọi ràng buộc danh tính series vẫn áp dụng.

### 11.1. Hai Infra Prometheus cùng scrape Kubernetes

Giả sử infra có HA replica A và B, cùng scrape kubelet rồi cùng tạo:

```text
service:cpu_usage_cores:rate5m{
  cluster="prod-east",namespace="checkout",service="checkout-api"
}
```

Nếu App Prometheus federation từ **cả hai** mà hai nguồn có cùng label set, series ở đích có thể bị **collision, duplicate sample hoặc out-of-order** tùy timestamps/tình huống ingest. Nếu một target label khác nhau được thêm vào, App Prometheus có thể thấy **hai series riêng** và phép `sum(...)` có thể **double count**.

**Không mặc định federation hai HA endpoints là dedup đúng.** Cần chọn chính sách rõ:

- Chỉ lấy một nguồn phù hợp với thiết kế failover, có giám sát và test khi nguồn đổi.
- Query qua một **read layer có HA dedup** và expose đúng dữ liệu nếu sản phẩm/hợp đồng hỗ trợ.
- Nếu thật sự cần cả hai copies để debug, giữ replica identity rõ và không cộng chúng như hai workloads độc lập.
- Không tự xóa nhãn replica/cluster chỉ để “hết hai đường” nếu không hiểu source identity.

### 11.2. Ví dụ double count

CPU thực tế của Checkout là 2,5 cores. Hai Infra Prometheus có cùng recording rule:

```text
service:cpu_usage_cores:rate5m{replica="a"} 2.5
service:cpu_usage_cores:rate5m{replica="b"} 2.5
```

Query:

```promql
sum by (cluster, namespace, service) (
  service:cpu_usage_cores:rate5m
)
```

có thể trả **5 cores** nếu cả hai copies tồn tại. Đó là sai số logic vì **nhân đôi bản đo**, không phải tài nguyên thật tăng.

### 11.3. Tại sao không chia 2?

Một sửa chữa dễ mắc:

```promql
sum(service:cpu_usage_cores:rate5m) / 2
```

Khi một replica down, query còn một copy 2,5 cores và chia 2 sẽ thành 1,25 cores. Cách này cũng sai nếu replicas có độ trễ không giống nhau. Dedup phải dựa vào **danh tính nguồn** và chiến lược failover, không dựa vào một hằng số.

### 11.4. Đo số copies theo key

Nếu recording rule được kỳ vọng có **một** series cho mỗi service/cluster/namespace:

```promql
count by (cluster, namespace, service) (
  service:cpu_usage_cores:rate5m{
    cluster="prod-east",namespace="checkout"
  }
)
```

Kết quả lớn hơn 1 cần được điều tra trước khi dùng phép `sum`. Có thể vì nhiều sources, nhãn replica hoặc nhiều rules cùng tạo kết quả. Nếu một service có nhiều **workloads thật** được cố ý phân theo `workload`, ngưỡng 1 phải điều chỉnh theo hợp đồng label thực tế.

### 11.5. Lưu ý riêng về external labels

Prometheus `external_labels` thường giúp phân biệt server/replica khi giao tiếp bên ngoài. Nhưng ở federation, **đừng giả định** mọi label bạn nhìn thấy trong local query của source hoặc đã khai báo trong config sẽ xuất hiện y hệt ở đích mà không kiểm tra. Hãy so:

1. Source `/api/v1/query`.
2. Source `/federate` exposition.
3. Destination `/api/v1/query`.

Nếu external labels/target labels khác nhau qua các tầng, ghi rõ quy tắc ưu tiên và đảm bảo không tạo collisions, duplicate series hoặc ghost aggregations.

## 12. Bảo mật federation và giới hạn quyền truy cập

`/federate` là **endpoint dữ liệu metrics** của Prometheus. Nó có thể tiết lộ tên hệ thống, địa chỉ target, phiên bản, resource usage và cả giá trị nhãn nhạy cảm nếu instrumentation sai.

### 12.1. `match[]` trong scrape job không phải access control

Trong config App Prometheus:

```yaml
params:
  'match[]':
    - '{service="checkout-api"}'
```

chỉ có nghĩa **client App Prometheus tự yêu cầu một subset**. Nếu nguồn cho phép một client khác gọi `/federate` với selector rộng, client đó có thể lấy **những series mà nó được endpoint cho phép truy cập**. Không dùng convention `match[]` của một client làm ranh giới bảo mật ở server nguồn.

Muốn giới hạn truy cập thực sự:

- Dùng network policy/firewall giữa namespaces hoặc VPCs.
- Bật TLS/mTLS, basic auth hoặc authorization thích hợp ở reverse proxy/theo khả năng sản phẩm.
- Với multi-tenant backend, kiểm soát tenant identity ở read/write layer, không chỉ bằng metric label.
- Xem quyền được phép query các metrics nhạy cảm trong source; nếu source Prometheus không hỗ trợ lọc quyền theo series như yêu cầu, cần tách TSDB/query gateway có chính sách phù hợp.
- Audit và giám sát những clients gọi federation endpoint.

### 12.2. Ví dụ cấu hình TLS/auth

Một scrape job qua HTTPS với thông tin xác thực **được quản trị ngoài bài học**:

```yaml
scrape_configs:
  - job_name: federation-infra-checkout
    scheme: https
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - '{__name__="service:cpu_usage_cores:rate5m",service="checkout-api"}'
    static_configs:
      - targets: ['infra-metrics.internal.example.org:443']
    tls_config:
      ca_file: /etc/prometheus/tls/internal-ca.crt
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/federation-token
```

Đây là **mẫu cấu hình**, không phải bằng chứng một endpoint thật tồn tại. Trong production:

- CA/token được mount/đổi vòng đời qua secret management, không commit vào repository.
- Token chỉ có quyền **read metrics** cần thiết, không có admin lifecycle/API.
- Chứng chỉ hostname/SNI và kết nối được kiểm tra đúng.
- Không dùng `insecure_skip_verify: true` để chữa lỗi TLS trừ khi có quyết định bảo mật rất cụ thể.

### 12.3. Nhãn nhạy cảm và cardinality

Nhãn động như `user_id`, raw URL, email, token hoặc request ID không phù hợp làm Prometheus labels. Federation có thể khiến chúng **được sao chép sang thêm một TSDB**, tăng chi phí và phạm vi lộ dữ liệu.

Giảm thiểu từ **instrumentation nguồn** và/hoặc policy ingestion, không dựa vào “chỉ ít người biết URL /federate”. Nếu source đã có dữ liệu nhạy cảm, cần quản trị retention và bản sao ở cả source/đích.

### 12.4. Tránh federation ngoài ranh giới tenant

Trong một tổ chức đa tenant, service A không được mặc nhiên federation metrics của service B chỉ vì cùng cluster. Cần một trong các phương án:

- Platform cung cấp **recording rules tổng hợp đã được cấp quyền** cho từng service.
- Một query gateway thực thi tenancy/authorization có kiểm toán.
- Tách Prometheus hạ tầng theo nhóm hoặc namespace phù hợp nếu policy yêu cầu.

Những lựa chọn này thường đáng ưu tiên hơn việc cho mọi team truy cập **toàn bộ** một nguồn Prometheus lớn.

## 13. Hiệu năng, cardinality và ngân sách scrape federation

Federation thêm tải ở **cả hai bên**: source phải tìm/chuyển series theo selector, target phải tải response và ingest lại samples vào TSDB, Grafana/PromQL có thêm dữ liệu để query.

### 13.1. Bài toán ước lượng khối lượng

Giả sử source có 100.000 series, nhưng Checkout chỉ cần 200 series service-level từ hai recording rules, federation scrape mỗi 30 giây.

```text
Selected series: 200
Federation interval: 30s
Approx. incoming samples: 200 / 30 ≈ 6,7 samples/s
```

Nếu cấu hình nhầm `match[]={job=~".*"}` (lưu ý selector chỉ có matcher match-empty như thế là không hợp lệ khi không có metric name hoặc matcher không rỗng khác), rồi mở sang nhiều metric names, số series được chọn có thể tăng rất nhiều. Với 100.000 series mỗi 30 giây:

```text
100.000 / 30 ≈ 3.333 samples/s
```

Chênh lệch **~500 lần** về samples/s so với 200 series, chưa kể response bytes, CPU lookup, indexes, labels, histogram payload và những series mới do source tạo.

Các số là **ước lượng lý thuyết** với mỗi series có một sample hiện tại, không phải đo thực tế; nhiều series stale hoặc type histogram phức tạp có chi phí khác.

### 13.2. Sample limit, timeout và body size

Các biện pháp:

```yaml
scrape_interval: 30s
scrape_timeout: 10s
sample_limit: 10000
body_size_limit: 32MB
```

- **`scrape_interval`:** tần suất request tới source; đừng mặc định nhỏ hơn cadence nguồn/rule rất nhiều.
- **`scrape_timeout`:** thời gian tối đa scrape; không được lớn hơn scrape interval theo kiểm tra cấu hình.
- **`sample_limit`:** nếu samples sau metric relabeling vượt hạn mức, **cả scrape thất bại**; nó không làm `/federate` chỉ trả 10.000 samples đầu.
- **`body_size_limit`:** có thể giới hạn kích thước response chưa nén; cần xác nhận hỗ trợ/giá trị ở version chạy.

Không đặt các giới hạn chỉ theo con số ví dụ. Thử với tập series được chọn và giữ headroom phù hợp.

### 13.3. Thay bộ lọc hơn là tăng giới hạn

Thay vì kéo toàn bộ:

```text
container_cpu_usage_seconds_total{cluster="prod-east"}
```

hãy cân nhắc kéo recording rule:

```text
service:cpu_usage_cores:rate5m{
  cluster="prod-east",namespace="checkout",service="checkout-api"
}
```

Nhưng đừng loại tất cả per-pod metrics khỏi nguồn: chúng có thể cần để debug ở Infra Prometheus. Federation chỉ chọn **subset** cho bên đích.

### 13.4. Không được quên chi phí index/TSDB ở đích

Mỗi series federation tạo dữ liệu lưu trữ ở TSDB đích theo retention của App Prometheus. Ngay cả khi source giữ 30 ngày còn App giữ 7 ngày, hai nơi đều dùng disk cho phần dữ liệu chồng lặp. Nếu chọn quá nhiều series, cardinality ở App Prometheus tăng, làm query/compaction/head series tốn tài nguyên.

Sửa bằng:

1. Rút subset `match[]`.
2. Tổng hợp tại nguồn với recording rules.
3. Giảm refresh/scrape khi vẫn đạt SLO.
4. Điều chỉnh retention của đích theo nhu cầu, hiểu rằng thay retention ảnh hưởng mọi dữ liệu ở đích.
5. Chọn kiến trúc query chung nếu cần lịch sử nhiều dịch vụ mà không cần ingest copies.

### 13.5. Native histograms cần cấu hình/protocol phù hợp

Prometheus hiện hành có hướng dẫn cụ thể: để scrape native histograms qua federation, dùng:

```yaml
scrape_native_histograms: true
```

trong scrape config ở đích, đồng thời content negotiation hỗ trợ protobuf. Khi cùng metric name có nhiều sample types, protobuf federation exposition có một số đặc điểm khác thường; cần kiểm tra bằng version và dữ liệu thật, không tự giả định text exposition sẽ giữ nguyên native histograms.

Nếu không sử dụng native histograms, **không bật chỉ để “cho đủ tính năng”** vì có thể ảnh hưởng tài nguyên/định dạng scrape. Nếu sử dụng classic histogram, cần xét toàn bộ `_bucket{le},_sum,_count` và cách tổng hợp để không làm p95 sai.

### 13.6. Lặp federation qua nhiều tầng gây tải và biến dạng dữ liệu

Ví dụ App A federate Infra, rồi Global Prometheus federate cả App A và Infra. Nếu global dùng selector rộng, cùng context metric có thể xuất hiện hai lần dưới nhãn khác nhau hoặc bị nhân đôi trong dashboards.

Nguyên tắc:

- Có **một đường phân phối được sở hữu rõ** cho mỗi nhóm metrics.
- Ghi lineage: exporter → source Prometheus → recording rule → federation job → destination.
- Nếu một layer khác cần số liệu, chọn **nguồn canonical** thay vì scrape mọi copy.
- Có test phát hiện duplicate series, xung đột labels và chênh lệch sample timestamps.

## 14. Quan sát sức khỏe federation bằng metrics và HTTP API

Một dashboard federation phải trả lời được **hai câu hỏi riêng**: App Prometheus có scrape được endpoint nguồn không, và **đúng các metrics ngữ cảnh cần thiết** có xuất hiện, còn mới, đúng nhãn hay không?

### 14.1. Kiểm tra target federation

Trên App Prometheus:

```promql
up{job="federation-infra-checkout"}
```

Giá trị `1`: lần scrape gần đây thành công; `0`: scrape lỗi. **Vector rỗng** có thể là job/target không còn trong discovery hoặc đang bị drop, không đồng nghĩa UP.

Các metrics tự động do Prometheus tạo cho scrape:

```promql
scrape_duration_seconds{job="federation-infra-checkout"}
```

```promql
scrape_samples_scraped{job="federation-infra-checkout"}
```

```promql
scrape_samples_post_metric_relabeling{job="federation-infra-checkout"}
```

| Metric | Câu hỏi nó giúp trả lời |
| --- | --- |
| `up` | Scrape endpoint có thành công không? |
| `scrape_duration_seconds` | Scrape có gần timeout không? |
| `scrape_samples_scraped` | Response chứa bao nhiêu samples? |
| `scrape_samples_post_metric_relabeling` | Sau metric relabeling còn bao nhiêu samples? |

Nếu `up=1` và `scrape_samples_scraped=0`, HTTP endpoint có thể trả response hợp lệ nhưng **không có series match**. Đừng kết luận ngữ cảnh CPU đã tồn tại chỉ từ `up`.

### 14.2. Xác minh metric mục tiêu

```promql
service:cpu_usage_cores:rate5m{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

Nếu vector rỗng, kiểm tra từng tầng: source recording rule, source `/federate`, target scrape, destination metric relabeling, nhãn sau ingestion, rồi mới tới Grafana.

### 14.3. Kiểm tra số copies cùng identity

```promql
count by (cluster, namespace, service) (
  service:cpu_usage_cores:rate5m{
    cluster="test-east",namespace="checkout"
  }
)
```

Nếu contract recording rule cho một series mỗi service và count lớn hơn 1, điều tra duplicate replicas/nguồn. Nếu contract có thêm nhãn `workload` thật sự phân biệt nguồn, cần điều chỉnh tiêu chí; không ép mọi dữ liệu per-workload về 1.

### 14.4. Đo sample freshness

```promql
time() - timestamp(
  service:cpu_usage_cores:rate5m{
    cluster="test-east",namespace="checkout",service="checkout-api"
  }
)
```

Đây là **tuổi của sample được instant query chọn**, đơn vị giây, không phải trực tiếp network latency. Ngưỡng cảnh báo cần dựa trên scrape/rule/federation intervals và SLO. Nếu series vắng, biểu thức có thể rỗng; không coi rỗng là freshness bằng 0.

### 14.5. Xem Targets API

```http
GET /api/v1/targets?state=active
```

Tìm federation target trên App Prometheus; kiểm tra `scrapeUrl`, `lastScrape`, `lastScrapeDuration`, `health`, `lastError` và target labels. Trong khi đó, trên Infra Prometheus kiểm tra recordings/rule evaluation ở **nguồn**, không chỉ nhìn dashboard ở đích.

### 14.6. Đánh giá chi phí

Quan sát thêm CPU/RAM/TSDB Head ở cả source và destination, HTTP request latency/size của federation endpoint nếu có metric, sample failures, recording-rule failures, số series và tốc độ samples/giây. Một federation target UP nhưng làm source Prometheus quá tải **không phải triển khai đạt chất lượng**.

## 15. Runbook: federation chạy nhưng ngữ cảnh thiếu hoặc sai

Chẩn đoán theo thứ tự **source recording rule → source /federate → destination scrape → destination TSDB → PromQL/Grafana**. Đừng thay nhiều thông số khi chưa biết tầng nào sai.

```mermaid
flowchart TD
    A["Dashboard thiếu hoặc sai ngữ cảnh"] --> B{"Source có series mục tiêu?"}
    B -->|Không| C["Kiểm tra kubelet/KSM, labels,<br/>recording rule, rule evaluation"]
    B -->|Có| D{"Source /federate trả series?"}
    D -->|Không| E["Kiểm tra match[], namespace,<br/>metric name, timestamp"]
    D -->|Có| F{"Federation target UP?"}
    F -->|Không| G["Kiểm tra URL, TLS, auth,<br/>timeout, size/sample limits"]
    F -->|Có| H{"App Prometheus có series?"}
    H -->|Không| I["Kiểm tra metric relabel,<br/>honor_labels, ingest errors"]
    H -->|Có| J{"Nhãn, freshness và giá trị đúng?"}
    J -->|Không| K["So timestamps, join keys,<br/>cluster identity, HA duplicates"]
    J -->|Có| L["Kiểm tra PromQL, dashboard,<br/>window và alert semantics"]
```

### 15.1. Source không có recording rule metric

Ví dụ `service:cpu_usage_cores:rate5m` rỗng ngay trên Infra Prometheus:

- Recording rule chưa load hoặc đang lỗi.
- Exporter không có samples mới hoặc `rate(...[5m])` thiếu mẫu.
- Các nhãn `service/label_app/cluster/namespace/pod` chưa được instrument/enrich.
- Join `on(cluster,namespace,pod)` không có key chung.
- Metadata `kube_pod_labels` bị drop hoặc không bật label allowlist.
- RHS có hơn một series cho cùng join key, gây lỗi many-to-many.

**Xử lý:** phân rã expression từ raw metrics → pod CPU → metadata → join → service sum. Sửa tại source; federation không tự tạo dữ liệu bị thiếu.

### 15.2. Source query có data, nhưng `/federate` không trả series

Kiểm tra:

1. `match[]` là **instant vector selector**, không phải `sum(rate(...))`.
2. Metric name, namespace/service/cluster khớp label values nguồn.
3. Request gửi đủ mọi tham số `match[]` sau URL encoding/reverse proxy.
4. Query thời điểm hiện tại: series còn active hay đã stale?
5. Kết nối đang trỏ vào đúng Infra Prometheus instance hay một replica khác?

Nếu `/api/v1/query` ở source có metric mà `/federate` rỗng, kiểm tra selector, mốc thời gian và request/proxy trước khi tăng scrape timeout.

### 15.3. Federation target DOWN

Các khả năng:

- DNS/network policy/firewall không cho App Prometheus tới Infra Prometheus.
- TLS/mTLS/token hết hạn hoặc không được cấp quyền.
- Cấu hình nhầm `metrics_path: /metrics` thay vì `/federate`.
- Source quá bận, scrape timeout.
- Response vượt `sample_limit`/`body_size_limit` hoặc format scrape không hợp lệ.
- Source HTTP lỗi hay bị reverse proxy rate limit.

Xem `lastError` trên trang Targets hoặc API, không tự tăng mọi limit. Nếu response quá lớn, **giảm selector và preaggregate** là giải pháp ưu tiên.

### 15.4. Target UP nhưng metric mục tiêu không có

Đây là tình huống khác với lỗi scrape:

- Source `/federate` trả hợp lệ nhưng selector match 0 samples.
- Một recording rule đã đổi tên hoặc ngừng tạo metric.
- Destination `metric_relabel_configs` drop metric.
- Label contract đổi sau deploy.
- Federation scrape thành công nhưng dữ liệu chưa kịp xuất theo cadence.

So `scrape_samples_scraped` với `scrape_samples_post_metric_relabeling` và kiểm tra chính metric cần dùng. `up=1` không bảo đảm có đủ context.

### 15.5. Nhãn nguồn bị đổi thành `exported_job`

Kiểm tra `honor_labels` trong destination federation job. Với `false`, khi có xung đột, Prometheus đích có thể gắn target job/instance và đổi nhãn cũ thành `exported_job/exported_instance`. Với `true`, nhãn source được giữ trong các trường hợp xung đột.

Sau khi sửa, xác minh lại **label set và tính duy nhất series**; thay đổi label identity có thể làm dashboard và recording rules chuyển sang series mới.

### 15.6. CPU bị nhân đôi

```promql
count by (cluster, namespace, service) (
  service:cpu_usage_cores:rate5m
)
```

Nếu xuất hai copies do hai source HA replicas, hãy sửa topology/replica policy, không sử dụng `sum(...)/2` vì khi một replica down sẽ gây undercount.

### 15.7. App QPS không ghép được với CPU

Kiểm tra `cluster,namespace,service` ở cả hai bên; không dùng `on(instance)` khi instance app là HTTP port còn instance hạ tầng là node/kubelet. Nếu tên service khác nhau, chuẩn hóa bằng metadata ở nguồn. Nếu một bên nhiều series trên cùng key, aggregate trước với semantics phù hợp.

### 15.8. Alert 5xx biến mất khi Infra Prometheus down

Nếu alert dùng:

```promql
(app_error_ratio > 0.05)
and on (cluster, namespace, service)
(service:cpu_usage_cores:rate5m > 2)
```

thì khi CPU metric vắng, `and` có thể trả vector rỗng, **che lỗi ứng dụng**. Giữ alert 5xx **độc lập**, còn context CPU là bổ sung. Tạo alert federation missing riêng; không biến một hệ thống giám sát phụ thành điểm lỗi chung cho việc phát hiện sự cố P0.

### 15.9. Không thấy 30 ngày dữ liệu đã có ở source

Nếu federation vừa bắt đầu hôm qua, destination chưa có lịch sử trước đó. `/federate` chỉ cung cấp current series, không tự backfill 30 ngày; lịch sử tương lai ở destination chịu retention của chính nó. Chọn hệ thống query chung/remote storage nếu thật sự cần lịch sử.

### 15.10. Bảng triệu chứng nhanh

| Triệu chứng | Kiểm tra trước | Tránh |
| --- | --- | --- |
| `/federate` rỗng | Source series, `match[]` và thời gian | Mở regex toàn TSDB |
| Target DOWN | `lastError`, TLS/auth, timeout, sample/size limit | Tăng limit vô hạn |
| Target UP, CPU rỗng | Rule nguồn và số samples scrape | Hiểu rỗng là CPU=0 |
| Có `exported_job` ngoài dự kiến | `honor_labels` và target labels | `labeldrop` bừa |
| Có nhiều copies | HA replicas, lineage, nhãn replica | `sum(...)/2` |
| Join many-to-many | RHS uniqueness, join keys | Chèn `group_left` tùy tiện |
| CPU stale | Timestamp, rule interval, federation scrape | Chỉ tăng Grafana refresh |
| Cảnh báo app im lặng khi infra down | Điều kiện `and` và thiếu series | Phụ thuộc context cho alert P0 |
| Destination TSDB tăng nhanh | Match scope, cardinality budget | Giảm retention để che lỗi |
| Historical data không đầy đủ | Federation bắt đầu khi nào? | Xem `/federate` như backup |
| Native histogram không tới đích | Scrape protocol, version và config | Coi text exposition luôn đủ |

## 16. Bài lab đối chứng: ghép QPS Checkout với CPU từ Infra Prometheus

**Mục tiêu:** trong **lab cô lập** có một App Prometheus và một Infra Prometheus, tạo được federation của hai series service-level, xác minh labels, dùng chung PromQL với metric ứng dụng và quan sát một tình huống thiếu ngữ cảnh. Lab không yêu cầu dừng hay thay đổi production Prometheus.

### 16.1. Điều kiện thực hành

Giả định:

```text
Infra source:
  infra-prometheus.monitoring.svc:9090
  cluster=test-east
  namespace=checkout
  service=checkout-api

App destination:
  app-prometheus.checkout.svc:9090
  app metric=http_requests_total{cluster,namespace,service,code}

Infra source recorded metrics:
  service:cpu_usage_cores:rate5m{cluster,namespace,service}
  service:memory_working_set_bytes{cluster,namespace,service}
```

Đây là **điều kiện giả lập**, không phải các metrics luôn có. Người học cần có quyền đọc cả hai endpoints, một bản lab Prometheus được phép sửa `scrape_configs` và nguồn có recording rules thật. Nếu không đáp ứng, thực hiện phần **đọc và phân tích giả lập**, không tự chỉnh production.

### 16.2. Bước 1 — Kiểm tra dữ liệu ứng dụng đang có

Trên App Prometheus trước khi thêm federation:

```promql
http_requests_total{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

Và:

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{
    cluster="test-east",namespace="checkout",service="checkout-api"
  }[5m])
)
```

Ghi:

- Có series hay không?
- Các labels định danh service/cluster/namespace có thật?
- Request metric là counter? Có đủ hai samples trong 5 phút để `rate()`?
- Có label `code` để phân loại 5xx không?
- Có nguy cơ app/infra dùng cùng tên service nhưng khác nghĩa không?

Nếu thiếu identity labels, phải sửa mapping hoặc điều chỉnh kế hoạch lab trước khi join.

### 16.3. Bước 2 — Kiểm tra recording rules tại source

Trên Infra Prometheus:

```promql
service:cpu_usage_cores:rate5m{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

```promql
service:memory_working_set_bytes{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

Ghi giá trị, timestamp và label sets. Nếu chưa có metrics, tạo recording rules trong một **lab được phép quản trị** theo mục 6 rồi chạy `promtool` validation; không xem một biểu thức giả lập chưa có series như bằng chứng thành công.

### 16.4. Bước 3 — Kiểm tra cardinality và tính duy nhất nguồn

```promql
count by (cluster, namespace, service) (
  service:cpu_usage_cores:rate5m{
    cluster="test-east",namespace="checkout"
  }
)
```

Với hợp đồng **một series per service**, kỳ vọng count = 1. Nếu >1, điều tra labels `replica,workload,source`; đừng chọn federation cả hai rồi dùng tổng. Nếu rỗng, source chưa sẵn sàng.

### 16.5. Bước 4 — Test endpoint `/federate` chỉ đọc

Trên máy có quyền mạng tới source:

```bash
curl -fsS -G \
  'http://infra-prometheus.monitoring.svc:9090/federate' \
  --data-urlencode 'match[]={__name__="service:cpu_usage_cores:rate5m",cluster="test-east",namespace="checkout",service="checkout-api"}' \
  --data-urlencode 'match[]={__name__="service:memory_working_set_bytes",cluster="test-east",namespace="checkout",service="checkout-api"}'
```

Kiểm tra:

- HTTP response thành công và có hai metric names.
- Source labels đúng.
- Value/timestamp có hợp lý?
- Không có metric ngoài `cluster/namespace/service` đã chọn.
- HTTP response size/số series trong ngân sách.

Nếu không có quyền mạng, không mở cổng Prometheus ra Internet chỉ để hoàn thành lab.

### 16.6. Bước 5 — Tạo federation scrape job trong lab

Thêm vào bản cấu hình App Prometheus **được phép thay đổi**:

```yaml
scrape_configs:
  - job_name: federation-infra-checkout
    metrics_path: /federate
    honor_labels: true
    scrape_interval: 30s
    scrape_timeout: 10s
    params:
      'match[]':
        - '{__name__="service:cpu_usage_cores:rate5m",cluster="test-east",namespace="checkout",service="checkout-api"}'
        - '{__name__="service:memory_working_set_bytes",cluster="test-east",namespace="checkout",service="checkout-api"}'
    static_configs:
      - targets: ['infra-prometheus.monitoring.svc:9090']
    sample_limit: 10000
```

Nếu lab yêu cầu TLS/auth, bổ sung cấu hình hợp lệ theo chính sách mạng của lab. Không thay toàn bộ scrape_configs đang có bằng một ví dụ rồi làm mất những job khác.

### 16.7. Bước 6 — Kiểm tra cấu hình và nạp vào lab

Trên nơi có đúng file cấu hình staging/lab:

```bash
promtool check config prometheus.yml
```

Sau đó người sở hữu triển khai **reload/restart đúng quy trình** của môi trường. Việc cập nhật các cờ command-line, mở lifecycle API hay chạy nhiều Prometheus cùng một data path không nằm trong phạm vi bài lab. Lưu lại config version để có thể rollback.

### 16.8. Bước 7 — Đọc target và scrape metrics trên App Prometheus

```promql
up{job="federation-infra-checkout"}
```

```promql
scrape_samples_scraped{job="federation-infra-checkout"}
```

```promql
scrape_duration_seconds{job="federation-infra-checkout"}
```

**Kỳ vọng:** `up=1`, có samples scrape tương ứng, thời gian scrape thấp hơn timeout với headroom đủ. Nếu có 0 samples, không chấm PASS mặc dù target UP.

### 16.9. Bước 8 — So source và destination về nhãn/timestamp

Chạy cùng series selector trên cả hai Prometheus:

```promql
service:cpu_usage_cores:rate5m{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

Kiểm tra:

- `cluster/namespace/service` không bị mất.
- `job/instance` có theo hợp đồng source và `honor_labels` không?
- Có một hay nhiều copies?
- Sample timestamp ở đích có chênh lệch trong ngân sách theo federation cadence không?
- Có bị duplicate/out-of-order errors trong target logs không?

**Không yêu cầu mọi timestamp của nguồn và đích trùng đến từng mili giây mà không xét cơ chế honor timestamps và rule cadence.**

### 16.10. Bước 9 — Đặt ba panels vào dashboard

Tạo ba panels trên **cùng App Prometheus data source**:

**QPS Checkout:**

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{
    cluster="test-east",namespace="checkout",service="checkout-api"
  }[5m])
)
```

**CPU Checkout:**

```promql
service:cpu_usage_cores:rate5m{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

**Memory Checkout:**

```promql
service:memory_working_set_bytes{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

Xem dữ liệu cùng khoảng thời gian và đơn vị. Nếu CPU tăng cùng QPS, ghi là **tương quan quan sát**, không tự gắn nhãn “do CPU gây 5xx”.

### 16.11. Bước 10 — Kiểm tra join keys an toàn

Để thử ratio CPU per request với traffic dương, chạy biểu thức ở mục 7.6. Trước đó đối chiếu:

```promql
count by (cluster, namespace, service) (
  service:cpu_usage_cores:rate5m
)
```

và:

```promql
count by (cluster, namespace, service) (
  http_requests_total{service="checkout-api"}
)
```

Counter raw có thể nhiều series per service, vì vậy **phải tính `rate()` và aggregate** trước khi chia. Mục tiêu là phép toán one-to-one ở cấp service, không phải join từng container với từng HTTP route.

### 16.12. Bước 11 — Kiểm tra kịch bản mất ngữ cảnh (chỉ lab)

Nếu lab cho phép thay đổi source có kiểm soát, có thể làm ngừng xuất **chỉ recording rule thử nghiệm** hoặc chặn federation scrape trong môi trường cô lập, ghi:

- `up` thay đổi thế nào?
- Series CPU stale sau thời gian nào?
- Dashboard có hiển thị missing/no-data chứ không giả 0?
- Alert ứng dụng 5xx có vẫn hoạt động độc lập không?
- Alert federation failure/missing có phát hiện không?

Nếu không có quyền tác động, dùng **sự cố lab đã ghi nhận** hoặc mô tả lý thuyết; đánh dấu kịch bản **NOT TESTED**, không đụng vào production.

### 16.13. Bước 12 — Kiểm tra ngân sách và tổng kết

Ghi lại trước/sau:

| Chỉ số | Trước federation | Sau federation | Kết luận |
| --- | --- | --- | --- |
| Source recording metric | Có/Không | Có/Không | Source sẵn sàng? |
| Federation target `up` | N/A | 0/1 | Scrape khỏe? |
| Scraped samples | N/A | Số đo | Có vượt ngân sách? |
| CPU context series ở App | Không | Có/Không | Đã enrich được? |
| Label identity | App only | So source/dest | Có collision? |
| Freshness age | N/A | Số giây đo | Đạt SLO? |
| TSDB head series đích | Baseline | Số đo | Cardinality delta? |
| QPS/CPU panels | QPS only | Cả hai | Có đúng scope? |
| App error alert độc lập | Đã kiểm tra | Đã kiểm tra | Không phụ thuộc infra? |
| Source CPU/RAM tải | Baseline | Số đo | Tăng chấp nhận? |

**Tiêu chí hoàn thành bài lab:** federation selector đúng; destination ingest được ít nhất một metric ngữ cảnh thật từ nguồn; nhãn và số lượng copies đúng; PromQL đồng thời query được QPS + CPU; mất nguồn không bị hiểu nhầm là CPU 0 hoặc che alert ứng dụng; ngân sách và freshness được đo. Không điền các giá trị giả lập vào cột “số đo” rồi tuyên bố đã chạy thành công.

## 17. Case study mở rộng: Checkout cần ngữ cảnh từ Payments

Cross-service federation không chỉ áp dụng app ↔ cluster monitoring. Nó còn có thể bổ sung **ngữ cảnh của dịch vụ phụ thuộc**, ví dụ Checkout gọi Payments để xác thực thanh toán. Đây là tình huống cần kỷ luật về **chủ sở hữu metric, phân vùng caller và chính sách tiết lộ dữ liệu giữa teams**.

### 17.1. Các hệ thống độc lập

```text
Checkout Prometheus:
  - http_requests_total{service="checkout-api",code=...}
  - checkout_payment_calls_total{dependency="payments",result=...}

Payments Prometheus:
  - payment_authorizations_total{consumer_service="checkout-api",result=...}
  - payment authorization latency histogram

Infra Prometheus:
  - service:cpu_usage_cores:rate5m{service="checkout-api"}
```

**Điều kiện dữ liệu:** Payments đã instrument `consumer_service` một cách đáng tin ở gateway/application, và chỉ xuất số liệu tổng hợp cần thiết. Không tự lấy một label caller từ logs hoặc IP rồi coi như danh tính được chứng thực. Nếu Payments không có metric theo consumer, việc federation **không tự bổ sung thông tin caller**.

### 17.2. Quy tắc sở hữu metric giữa hai teams

Payments team quản lý một recording rule:

```yaml
groups:
  - name: payments-consumer-context
    interval: 30s
    rules:
      - record: payments:auth_failures:rate5m
        expr: |
          sum by (cluster, environment, consumer_service) (
            rate(payment_authorizations_total{
              result="error"
            }[5m])
          )
```

Chỉ thích hợp nếu:

- `payment_authorizations_total` là **counter**, có nhãn `result` và `consumer_service` được xác minh.
- `cluster/environment` có trên source.
- Nhãn `consumer_service` thực sự định danh Checkout, không có dữ liệu tenant khác bị gộp.
- Payments team đồng ý expose metric tổng hợp này theo policy.

Checkout chỉ cần federation:

```yaml
- job_name: federation-payments-context
  metrics_path: /federate
  honor_labels: true
  scrape_interval: 30s
  params:
    'match[]':
      - '{__name__="payments:auth_failures:rate5m",cluster="test-east",environment="staging",consumer_service="checkout-api"}'
  static_configs:
    - targets: ['payments-prometheus.payments.svc:9090']
```

**Không federate toàn bộ Payments metrics hoặc customer IDs** chỉ để biết checkout payment failures. Một tập series đã tổng hợp theo consumer thường đáp ứng ngữ cảnh đủ dùng và giảm rủi ro thông tin nhạy cảm.

### 17.3. Dashboard theo ba nguồn ngữ cảnh

Tại Checkout Prometheus sau khi có dữ liệu:

**Tín hiệu ứng dụng Checkout:**

```promql
sum(
  rate(http_requests_total{
    service="checkout-api",code=~"5.."
  }[5m])
)
```

**Tín hiệu lỗi từ Payments cho Checkout:**

```promql
payments:auth_failures:rate5m{
  cluster="test-east",environment="staging",
  consumer_service="checkout-api"
}
```

**CPU Checkout từ Infra:**

```promql
service:cpu_usage_cores:rate5m{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

Ba panel cho phép so **các tín hiệu có liên quan**, không bắt buộc một vector join. Vì Payments có nhãn `consumer_service` chứ không phải `service`, không được dùng `on(service)` trực tiếp để ghép, nếu chưa chủ động chuẩn hóa labels cùng ngữ nghĩa. Trong nhiều case, đặt cạnh nhau và drill-down link **an toàn hơn** một phép join giả tạo.

### 17.4. Timeline sự cố giả lập

| Thời điểm | Checkout 5xx/s | Payments auth failures/s cho Checkout | Checkout CPU | Nhận xét |
| --- | ---: | ---: | ---: | --- |
| 11:00 | 0,5 | 0,2 | 1,1 cores | Bình thường |
| 11:05 | 0,8 | 0,3 | 1,2 cores | Bình thường |
| 11:10 | 32 | 30 | 1,3 cores | Có thể lỗi dependency Payments |
| 11:15 | 25 | 24 | 1,2 cores | Lỗi vẫn kéo dài, CPU chưa tăng đáng kể |
| 11:20 | 1,0 | 0,8 | 1,1 cores | Hai tín hiệu cùng hồi phục |

Đây là **số giả lập**. Giả thuyết hợp lý là Payments trả lỗi làm Checkout 5xx, nhưng vẫn cần logs/traces/request IDs **được lưu ở hệ thống thích hợp** để chứng minh quan hệ nhân quả, và xem timeout/retry policies. Prometheus không tự thay distributed tracing.

### 17.5. Tại sao không để Payments federation Checkout ngược lại?

Nếu mỗi team federation metrics của mọi dependencies rồi quay sang federation lẫn nhau, bạn có thể tạo vòng lặp dữ liệu: Checkout → Payments → Checkout. Cần có **quyền sở hữu hướng dữ liệu rõ ràng**:

- Payments **sở hữu** metric payment authorization và recording rules đã tổng hợp.
- Checkout **là consumer** của subset liên quan đến Checkout.
- Hạ tầng **sở hữu** CPU/pod resource metrics.
- Không một team nào tự federation mọi raw metrics của tất cả các team khác.
- Khi có nhu cầu tổng hợp toàn hệ thống, thiết kế một query layer hoặc hệ thống metrics tập trung theo governance thay vì tạo mesh vòng lặp.

### 17.6. Các câu hỏi cần kiểm chứng trước khi áp dụng

1. Payments errors có thực sự biểu diễn **lỗi từ Payments** hay lỗi do Checkout gửi request sai?
2. `consumer_service` có spoof được không? Có phân quyền dựa trên nhãn này không?
3. Recording rule có tách đúng `cluster/environment` không?
4. Hai Prometheus có scrape/rule cadence khác nhau bao nhiêu?
5. Có lộ metrics của consumers khác khi client tự đổi `match[]` không?
6. Khi Payments Prometheus mất kết nối, alert 5xx Checkout có vẫn hoạt động không?
7. Các metrics đã ghi sang Checkout có retention và chính sách xóa riêng không?

Case study này minh họa: **federation bổ sung bối cảnh khi ranh giới ownership và metric contract rõ**, không phải cách ghép mọi thứ vào một biểu thức duy nhất.

## 18. Bài tập vận dụng có đáp án

### Bài 1 — Hướng scrape của cross-service federation

App Prometheus muốn lấy metric CPU đã tổng hợp từ Infra Prometheus. Bên nào phải có `scrape_configs` tới `/federate`?

**Đáp án:** **App Prometheus (đích)** cấu hình scrape source Infra Prometheus, ví dụ `metrics_path: /federate`, `targets: [infra-prometheus:9090]`. App Prometheus **gửi GET** và nhận dữ liệu trong HTTP response. Infra Prometheus không tự push dữ liệu nếu chỉ cấu hình federation.

### Bài 2 — Khác hierarchical federation ở điểm nào?

Platform team muốn 50 clusters chỉ xuất service-level QPS tổng hợp lên Prometheus global. Checkout team chỉ muốn CPU/memory của Checkout từ Prometheus hạ tầng.

**Đáp án:** Trường hợp đầu là **hierarchical federation** (đi từ nhiều nguồn cấp dưới lên một tầng tổng hợp). Trường hợp sau là **cross-service federation** (bổ sung tập metrics liên quan từ một dịch vụ/nguồn khác vào Prometheus của Checkout).

### Bài 3 — `match[]` có được dùng `sum(rate(...))`?

Một người cấu hình:

```yaml
params:
  'match[]':
    - 'sum by (service) (rate(http_requests_total[5m]))'
```

**Đáp án:** **Không.** `match[]` yêu cầu instant vector selector, không phải PromQL expression tổng hợp. Tạo **recording rule** trên source rồi federation bằng selector cho tên metric đã ghi.

### Bài 4 — Nhiều `match[]` áp dụng phép gì?

Hai `match[]` lần lượt chọn metric CPU và memory.

**Đáp án:** Endpoint chọn **hợp (union)** của các tập series match. Nó không yêu cầu một series phải vừa có tên CPU vừa có tên memory.

### Bài 5 — Federation có copy 90 ngày lịch sử không?

Infra Prometheus đã có CPU history 90 ngày. App mới bắt đầu federation từ hôm nay.

**Đáp án:** **Không tự backfill 90 ngày**. `/federate` cung cấp các series hiện tại được chọn. App Prometheus bắt đầu ingest các mẫu từ lần scrape mới; lịch sử đã có ở source vẫn nằm ở source theo retention của source.

### Bài 6 — Vì sao cần `honor_labels: true`?

Source có `job="kubelet"`, target federation có `job_name="federation-infra"`.

**Đáp án:** Khi có xung đột, `honor_labels: true` bảo toàn nhãn của source. Nếu false, nhãn source có thể được chuyển thành `exported_job`, còn `job` trở thành giá trị target scrape, khiến dashboard/rules lọc nhầm.

### Bài 7 — App và infra cùng có nhãn `instance`, join được không?

App `instance="checkout-a:8080"`; infra `instance="node-a:10250"`.

**Đáp án:** **Không dùng `on(instance)`** nếu chúng biểu diễn hai loại target khác nhau. Cần ánh xạ pod → service và giữ `cluster/namespace/service` thống nhất, hoặc chỉ đặt biểu đồ cạnh nhau.

### Bài 8 — Tạo `service` từ đâu?

Metric `container_cpu_usage_seconds_total` chỉ có `namespace,pod,container`, còn kube-state-metrics có `kube_pod_labels{label_app="checkout-api"}`.

**Đáp án:** Enrich CPU per-pod bằng metadata qua vector matching trên `cluster,namespace,pod`, dùng `label_replace()` để chuyển `label_app` thành `service` rồi `sum by(cluster,namespace,service)`. Phải có label allowlist và bảo đảm metadata unique; federation không tự thực hiện mapping này.

### Bài 9 — Tại sao join báo many-to-many?

Sau khi HA scrape kube-state-metrics, một pod có hai metadata series cùng join key.

**Đáp án:** `group_left` yêu cầu phía “one” có **một** series trên mỗi join key. Cần sửa duplicate source/replica labels hoặc preaggregate có ý nghĩa để đảm bảo uniqueness; không thêm `group_left` tùy tiện để vượt lỗi.

### Bài 10 — CPU cores được tính từ đâu?

Một recording rule dùng:

```promql
rate(container_cpu_usage_seconds_total[5m])
```

**Đáp án:** Đây là **CPU-seconds/second**, thường tương đương CPU cores trung bình trong 5 phút. Không cần `rate()` thêm lần nữa trên recording rule đã chứa kết quả rate.

### Bài 11 — CPU/QPS có đơn vị gì?

CPU record trả 3 cores, ứng dụng phục vụ 600 req/s.

**Đáp án:** `3 CPU-seconds/second ÷ 600 requests/second ≈ 0,005 CPU-seconds/request`, tức khoảng **5 ms CPU time/request** trong mô hình trung bình. Không phải latency request hoặc thời gian CPU thực của riêng từng request nếu còn background work/sidecars.

### Bài 12 — Vì sao số CPU bị nhân đôi?

Hai Infra HA replicas cùng xuất record `2,5 cores`, App federation cả hai. Sau aggregation tổng là `5 cores`.

**Đáp án:** Đây có thể là **HA duplicate measurements**. Phải dùng một source canonical hoặc query layer/chiến lược dedup được hỗ trợ, và kiểm tra labels. Không chia cứng tổng cho 2 vì một replica down sẽ làm undercount.

### Bài 13 — `sample_limit` có tự giữ 10.000 series đầu tiên?

Federation response có 20.000 samples, scrape job đặt `sample_limit: 10000`.

**Đáp án:** **Không.** Với Prometheus, vượt sample limit sau metric relabeling khiến **toàn bộ scrape thất bại**. Phải giảm selector `match[]`/preaggregate hoặc điều chỉnh ngân sách khi thực sự cần, không xem đây là pagination/truncation.

### Bài 14 — Khi `up=1` nhưng context metric rỗng

Federation target `up=1` và `scrape_samples_scraped=0`.

**Đáp án:** HTTP scrape thành công nhưng không có samples được lấy. Kiểm tra source recording rule, `match[]`, labels, staleness và `/federate` raw response. `up=1` **không chứng minh metric cần thiết đã có**.

### Bài 15 — Query `time()-timestamp()` đo gì?

Một service context metric có sample age 110 giây.

**Đáp án:** Nó biểu diễn **tuổi của sample PromQL instant selector chọn**, không tự động bằng độ trễ network của federation. Cần so scrape interval, rule cadence, nguồn metrics, caching và timestamp semantics để giải thích.

### Bài 16 — CPU rỗng và CPU 0 khác nhau?

Khi nguồn bị mất, dashboard tự gán 0 cores cho Checkout.

**Đáp án:** **Sai diễn giải.** “Không có series” có thể do target DOWN, selector sai hoặc stale; CPU=0 là giá trị được đo bằng 0. Hiển thị no-data/unknown và cảnh báo federation failure riêng.

### Bài 17 — Alert 5xx có nên bắt buộc CPU >2 cores?

Alert ứng dụng dùng `error_ratio > 5% and on(...) cpu > 2`.

**Đáp án:** Không nên làm **cổng bắt buộc cho alert P0**, vì khi federation mất CPU series, toàn biểu thức có thể rỗng, làm 5xx không được báo. Giữ alert ứng dụng độc lập; context CPU để chẩn đoán hoặc alert phụ.

### Bài 18 — Grafana hai data sources có thay thế federation hoàn toàn?

Grafana vẽ App QPS và Infra CPU ở hai panels từ hai Prometheus khác nhau.

**Đáp án:** Với **quan sát trực quan**, có thể đủ và không cần copy series. Nhưng một biểu thức **PromQL vector matching duy nhất** chạy ở App Prometheus không thể tự đọc metrics từ Prometheus thứ hai nếu chưa có federation hoặc query layer tích hợp; Grafana transformations không phải PromQL distributed engine.

### Bài 19 — Cross-service hay remote write để lưu dài hạn?

Một tổ chức cần giữ mọi metrics từ 100 clusters trong 365 ngày.

**Đáp án:** Federation không mặc định là giải pháp backup/long-term. Cân nhắc **remote write tới long-term backend** hoặc query/storage architecture phù hợp. Nếu chỉ cần ít service-level aggregates hiện tại, federation có thể đáp ứng mà không cần ingest lại mọi metric.

### Bài 20 — `match[]` giới hạn quyền xem dữ liệu?

App config chỉ match Checkout, nhưng một client khác có thể gọi `/federate` với selector rộng từ cùng endpoint nguồn.

**Đáp án:** `match[]` trong config là **lựa chọn của client**, không phải một policy authorization. Cần network policies/TLS/auth/tenant isolation hoặc query gateway giới hạn quyền. Không mở federation endpoint công khai vì cho rằng mọi client tự tuân thủ selector “đẹp”.

### Bài 21 — Service Checkout cần số liệu từ Payments

Payments có metric `payment_authorizations_total{consumer_service="checkout-api",result="error"}`. Làm sao bổ sung context mà không kéo toàn Payments TSDB?

**Đáp án:** Payments team tạo recording rule lỗi/s theo `consumer_service`, Checkout federation **chỉ** series record của consumer Checkout. Đồng thời giữ quyền đọc/caller identity đúng, không xuất nhãn người dùng hoặc mọi tenant.

### Bài 22 — Có thể join Checkout và Payments bằng `on(service)` ngay?

Checkout metric có `service="checkout-api"`, Payments metric có `consumer_service="checkout-api"`.

**Đáp án:** **Không trực tiếp** vì hai bên dùng tên nhãn khác nhau và có thể khác namespace. Có thể đặt panels cạnh nhau; nếu cần join, chuẩn hóa nhãn có cùng ngữ nghĩa và giữ cluster/tenant/consumer identity rõ. Không bỏ tất cả join keys để ép kết quả.

### Bài 23 — Native histogram có tự chạy qua federation text không?

Prometheus nguồn có native histogram, đích chỉ scrape text exposition.

**Đáp án:** Không bảo đảm. Tài liệu Prometheus hiện hành yêu cầu `scrape_native_histograms: true` và content negotiation protobuf phù hợp khi federation native histograms. Phải kiểm tra version, sample types và query ở đích; không suy từ việc classic `_bucket` vẫn có.

### Bài 24 — Federation mỗi 30 giây với 500 series

Giả sử mỗi lần federation trả 500 series có một sample hiện tại, scrape mỗi 30 giây.

**Đáp án:**

```text
500 / 30 ≈ 16,7 samples/second
```

Đây là ước lượng tốc độ ingest **tại đích** cho subset đó, không phải lưu lượng thực trong byte; source cũng phải xử lý request và response, và histogram/labels có overhead khác.

### Bài 25 — Đổi tên nhãn `cluster` có thể gây gì?

Một team đổi `cluster="prod-east"` thành `cluster="production-east"` trong source recording rules.

**Đáp án:** Đích có thể thấy **series identity mới**; dashboards/rules lọc tên cũ không còn match, time series bị chia ở mốc đổi. Cần migration labels, kiểm tra source/đích và cập nhật consumers có kiểm soát. Không gộp hai clusters tùy tiện để che lỗi.

### Bài 26 — Vòng lặp federation giữa Checkout và Payments

Checkout federate Payments, Payments lại federate toàn bộ Checkout metric, Global federate cả hai. Rủi ro lớn nhất?

**Đáp án:** Không rõ nguồn canonical, duplicate copies, cardinality tăng, timestamps/labels biến đổi, phụ thuộc vòng lặp và alert khó giải thích. Thiết kế DAG có ownership/lineage rõ, chọn subset theo consumer và cân nhắc query layer tập trung khi nhu cầu vượt phạm vi cross-service.

### Bài 27 — Tính tỷ lệ lỗi HTTP khi không có traffic

Panel tính `rate(5xx)/rate(all)` và đôi lúc không có traffic, mẫu số bằng 0.

**Đáp án:** Không coi 0/0 là 0% lỗi. Cần xử lý no-traffic riêng, có kiểm soát lượng mẫu và SLO. Việc bổ sung CPU context không sửa semantics lỗi tỷ lệ HTTP.

### Bài 28 — CPU tăng cùng 5xx có đủ xác định root cause?

Trong case study, CPU tăng vào phút 10:10 và HTTP 5xx cũng tăng.

**Đáp án:** **Chưa đủ để kết luận nhân quả.** Cần kiểm tra CPU saturation/throttling, dependencies, logs, traces, deployment events và retry behavior. Federation giúp đưa các tín hiệu vào cùng cửa sổ quan sát, không thay distributed tracing.

## 19. Checklist triển khai cross-service federation trong production

| Kiểm tra | Tiêu chí đạt |
| --- | --- |
| Mục tiêu ngữ cảnh rõ? | Biết cần CPU, memory, restart, dependency errors hay tín hiệu nào |
| Chọn đúng architecture? | Federation phù hợp hơn remote write/query layer/Grafana multiple data sources |
| Source ownership rõ? | Platform/Payments team sở hữu recordings và metric contract |
| Direction pull rõ? | Destination scrape source `/federate`, không nhầm remote write |
| Chỉ chọn subset cần thiết? | `match[]` có metric name + cluster/namespace/service/consumer phù hợp |
| `match[]` hợp lệ? | Mỗi entry là instant vector selector, không có `sum(rate(...))` |
| Nhiều selector được hiểu đúng? | Nhiều `match[]` là hợp các series |
| Source recording rules tồn tại? | Có samples thật, rule evaluations thành công |
| Recording rule name ổn định? | Consumer được thông báo khi đổi metric/labels |
| Không giả định nhãn service? | Mọi app/infra metrics có mapping dịch vụ được kiểm chứng |
| Pod mapping chính xác? | Cluster/namespace/pod uniqueness, metadata allowlist và ownership |
| Giữ ranh giới cluster? | Không ghép/gộp nhầm clusters có tên service giống nhau |
| `honor_labels: true`? | Nhãn nguồn được giữ khi xung đột với nhãn scrape target |
| Job/instance identity đã so? | Source exposition và destination series được kiểm chứng |
| External labels đã đối chiếu? | Không suy đoán, kiểm tra actual labels ở cả hai nơi |
| Không có HA duplicate? | Một canonical copy per service theo contract, có test failover |
| Không bỏ labels để tránh duplicate? | Không dùng `sum(...)/2` hoặc `labeldrop` thiếu kiểm chứng |
| `scrape_interval` hợp lý? | Phù hợp source rule cadence và SLO freshness |
| `scrape_timeout` hợp lệ? | Nhỏ hơn scrape interval, có headroom |
| `sample_limit` hợp lý? | Đủ ngân sách, hiểu vượt limit làm scrape fail |
| `body_size_limit` nếu có? | Phù hợp response và version config |
| Native histograms cần không? | Nếu cần có `scrape_native_histograms`/protobuf và test readback |
| Endpoint có bảo vệ? | Network policy, TLS/auth và quyền read-only |
| Không nhầm `match[]` với ACL? | Source authorization thực sự chặn client ngoài phạm vi |
| Sensitive labels bị kiểm soát? | Không đưa user/email/token/request IDs vào metrics |
| Có giới hạn cardinality? | So scraped/post-relabel samples và TSDB Head trước/sau |
| Có quan sát chi phí source? | CPU/RAM/source query latency, số federation consumers |
| App target UP? | `up{job="federation-infra-checkout"}=1` nhưng còn kiểm tra metric |
| Metric mục tiêu thật sự có? | Query tại destination không rỗng, đúng labels |
| Freshness có đo? | So timestamp sample và SLO, không dựa vào HTTP status |
| Phân biệt no-data với zero? | Dashboard thể hiện missing/unknown khi federation lỗi |
| Counter aggregation đúng? | `rate` trước `sum`, không lấy rate của sum counter |
| Join keys đầy đủ? | `cluster,namespace,service` và uniqueness được xác minh |
| Không làm alert P0 phụ thuộc context? | Alert app 5xx độc lập dù infra mất |
| Alert federation missing riêng? | Có phát hiện scrape fail và context stale/absent |
| Không tự gộp hai sources thật? | Service ownership và metadata được review |
| Không có federation loop? | Topology có lineage, nguồn canonical rõ |
| Dữ liệu lịch sử được hiểu đúng? | Không coi `/federate` là backfill/backup source TSDB |
| Retention destination phù hợp? | TSDB đích chịu chi phí/lưu giữ bản sao đã ingest |
| Có test trong lab? | Mẫu source/đích, label/timestamp, failover/no-data, cardinality |
| Config được xác minh? | `promtool check config` và Targets readback thành công |
| Có cách rollback? | Quản lý phiên bản config/rule, owner và deployment process |
| Có runbook/tracing? | Khi CPU + 5xx tăng, phối hợp logs/traces để phân tích nguyên nhân |

## 20. Tóm tắt và phương pháp ra quyết định

Cross-service federation đưa **một tập series hiện tại được lựa chọn** từ Prometheus nguồn vào Prometheus đích, để nguồn đích có thể sử dụng dữ liệu đó cùng metrics ứng dụng trong **một PromQL engine**.

```text
Infra / Payments metrics
        │
        │ scrape → recording rules tại source
        ▼
Prometheus nguồn
        │ GET /federate?match[]=... (đích chủ động kéo)
        ▼
Prometheus Checkout
        │
        ├── App QPS / HTTP 5xx
        ├── Federated service CPU / memory
        └── Federated dependency error context
        │
        ▼
PromQL / Grafana / Alerts / Runbook
```

### 20.1. Năm nguyên tắc không được quên

1. **Federation không đồng nghĩa sao chép toàn bộ TSDB.** `/federate` công bố giá trị hiện tại của các series match; không backfill lịch sử. `match[]` yêu cầu instant vector selectors và nhiều matchers kết hợp theo phép hợp.
2. **Giữ đúng danh tính nguồn.** `honor_labels: true` giữ nhãn scrape source khi xung đột. Để đối chiếu ứng dụng với hạ tầng, cần contract `cluster/namespace/service` và ánh xạ pod metadata đáng tin, không join theo `instance` nếu tên nhãn có nghĩa khác.
3. **Tổng hợp tại nguồn và chỉ lấy ngữ cảnh cần thiết.** Recording rules có thể giảm cardinality và chi phí chuyển dữ liệu, nhưng không miễn chi phí evaluation/ingest. Selector rộng dễ nhân tải lên cả source và destination.
4. **Không đánh đồng tương quan với nguyên nhân.** CPU và 5xx cùng tăng gợi ý hướng điều tra, không chứng minh causal link. Giữ alerts ứng dụng độc lập khi federation thất bại; series vắng không phải giá trị 0.
5. **Đánh giá toàn bộ đường dữ liệu.** Cần kiểm tra source rule → raw `/federate` → target scrape → destination TSDB → PromQL/Grafana, cùng freshness, duplicates, security, sample limits, retention và rollback.

### 20.2. Khi nào nên dùng cross-service federation?

Nên cân nhắc khi một Prometheus của dịch vụ chỉ thiếu **một vài metrics ngữ cảnh đã được tổng hợp** từ hệ thống khác, có **quyền sở hữu/permission rõ**, cadence gần hiện tại phù hợp và ngân sách series nhỏ. Khi cần **truy vấn mọi metric/histories của nhiều clusters**, long-term storage, HA query dedup phức tạp hoặc multi-tenant access chi tiết, cần đánh giá query layer hoặc remote storage thay vì tạo một mạng lưới federation chồng chéo.

Một thiết kế tốt không hỏi “có thể federate bao nhiêu metric?” mà hỏi **“cần bổ sung metric nào để trả lời một câu hỏi vận hành quan trọng mà vẫn bảo toàn danh tính, độ đúng và khả năng cảnh báo?”**.

### Tài liệu tham khảo chính thức

- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/): hierarchical và cross-service federation, `/federate`, `match[]`, `honor_labels` và native histogram.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `params`, `honor_labels`, `honor_timestamps`, `external_labels`, `sample_limit`, `body_size_limit` và metric relabeling.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vector selectors, matchers, lookback/staleness, timestamps.
- [Prometheus — Operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/): `on(...)`, `ignoring(...)`, `group_left`, aggregation và many-to-one matching.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `label_replace`, `timestamp`, `time` và xử lý counter/reset.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): tổ chức recording rule groups và hiệu quả preaggregation.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for` và ngữ nghĩa alert expressions.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/query_range`, `/targets` và kiểm tra dữ liệu thực.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check config` và kiểm tra cấu hình/rules.
- [Prometheus — Native Histograms](https://prometheus.io/docs/specs/native_histograms/): scrape protocol và các kiểu histogram trong federation.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): bảo vệ các endpoint Prometheus và dữ liệu metrics.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): đối chiếu federation (pull selected current series) với remote write (push samples từ WAL).
- [Kubernetes — kube-state-metrics project](https://github.com/kubernetes/kube-state-metrics): metadata pod/namespace labels và khả năng allowlist theo phiên bản triển khai.
