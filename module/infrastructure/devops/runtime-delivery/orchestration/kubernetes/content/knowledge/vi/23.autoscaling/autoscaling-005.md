# Custom metric, external metric và yêu cầu bộ chuyển đổi phù hợp

## 1. Bài toán: HPA đã tạo nhưng metrics vẫn là “unknown”

Một ứng dụng xử lý thanh toán chạy bằng `Deployment` với ba Pod. Nhóm muốn tự tăng replica khi lưu lượng HTTP tăng hoặc khi hàng đợi công việc còn nhiều thông điệp chưa xử lý. Họ tạo `HorizontalPodAutoscaler` (HPA) dùng metric `http_requests_per_second` hay `queue_messages_ready` và thấy API server báo `created`. Tuy nhiên, `kubectl get hpa` hiển thị `<unknown>` ở TARGETS, còn `kubectl describe hpa` ghi không lấy được metric.

Nguyên nhân có thể **không nằm ở Deployment hay công thức HPA**: Kubernetes không tự biết metric kinh doanh hoặc dữ liệu hàng đợi. HPA cần **Metrics API phù hợp**, một **adapter** chuyển truy vấn Kubernetes thành truy vấn hệ thống quan sát/nguồn dữ liệu, và dữ liệu metric thật với đơn vị, nhãn, quyền truy cập và độ mới hợp lệ.

Bài học này thuộc chương **Tự động mở rộng** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nội dung liên hệ từ Pod, Deployment, Service, networking, scheduling và RBAC đến tự động mở rộng, giám sát và vận hành workload an toàn theo nguyên tắc trạng thái mong muốn.

### Sau bài học, bạn có thể

1. Phân biệt **resource metrics**, **custom metrics** và **external metrics** khi HPA đánh giá tải.
2. Nhận diện ba nhóm API: `metrics.k8s.io`, `custom.metrics.k8s.io` và `external.metrics.k8s.io`.
3. Giải thích vì sao **metrics-server không tự cung cấp custom/external metrics** và adapter cần những phụ thuộc nào.
4. Viết HPA `autoscaling/v2` dùng `Pods`, `Object` hoặc `External` metric và hiểu `Value`/`AverageValue`.
5. Tính số replica đề xuất, xử lý nhiều metric, ngưỡng tolerance, giới hạn min/max và scale behavior.
6. Đọc trạng thái HPA, Events, APIService, adapter và metric source để xử lý lỗi `FailedGetPodsMetric`, `FailedGetObjectMetric` hoặc `FailedGetExternalMetric`.
7. Thiết kế metric theo đúng scope, selector, đơn vị và freshness để tránh tự động mở rộng sai hoặc tăng chi phí.
8. Thực hiện lab **chỉ đọc** các API đã có và lab HPA giới hạn replica **chỉ khi metric/adapter được cấu hình trước**.
9. Xác định ranh giới giữa HPA, node autoscaler, Vertical Pod Autoscaler (VPA) và các hệ điều khiển theo event như KEDA.

> **An toàn:** Không cài metrics adapter, KEDA, Prometheus, APIService hoặc thay RBAC cấp cluster trong bài lab. Không chạy benchmark tăng tải vào ứng dụng thật, không đổi HPA/VPA production và không tạo hàng đợi/cloud resource chỉ để “thấy scale”. Các tên metric dưới đây có phần **minh họa**, không có nghĩa cluster của bạn đã xuất bản chúng. Chỉ apply HPA khi adapter và metric có thật, đã được phép dùng, và có giới hạn replica/cost rõ ràng.

## 2. Nhắc lại HPA: bộ điều khiển thay đổi replica theo tín hiệu tải

### 2.1. HPA quan sát và ghi gì?

`HorizontalPodAutoscaler` là controller Kubernetes liên tục:

1. Đọc `scaleTargetRef` tới một workload có hỗ trợ **scale subresource**, chẳng hạn `Deployment` hoặc `StatefulSet`.
2. Truy vấn metric do `spec.metrics[]` yêu cầu thông qua Kubernetes metrics APIs.
3. Tính số replica đề xuất dựa trên giá trị hiện tại và mục tiêu.
4. Giới hạn bởi `minReplicas`, `maxReplicas`, tolerance và `spec.behavior`.
5. Cập nhật **scale subresource** của workload nếu cần.
6. Ghi `status.currentMetrics`, `desiredReplicas`, `currentReplicas`, conditions và Events.

```mermaid
flowchart LR
    SRC["Application / Queue / Monitoring"] --> AD["Adapter / Metrics provider"]
    AD --> API["Kubernetes Metrics API"]
    HPA["HPA controller"] -->|"GET metrics"| API
    HPA -->|"UPDATE /scale"| DEP["Deployment / StatefulSet"]
    DEP --> POD["Pod replicas"]
    SCH["Scheduler / Nodes"] --> POD
    POD -. "emit / influence metrics" .-> SRC
```

HPA không trực tiếp tạo Pod và **không tự tăng số node**. Sau khi HPA cập nhật desired replicas, Deployment/StatefulSet controller quản Pod; scheduler phải tìm node phù hợp. Nếu cluster thiếu CPU, memory, storage hoặc node, Pod mới có thể `Pending` dù HPA đã tính đúng.

### 2.2. Điều kiện cần trước mọi metric

- Workload được trỏ tới tồn tại, namespace phù hợp, có `/scale` subresource và quyền để HPA controller cập nhật scale.
- `minReplicas` và `maxReplicas` hợp lý, không gây tăng tải/chi phí vượt ngân sách.
- Pod template có resource requests/limits thích hợp với workload và khả năng scheduler; **custom/external metrics không tự thay thế** việc đặt resource requests.
- Adapter/metric source khỏe, metric mới, định danh đúng workload và đủ quyền đọc.
- Có công cụ quan sát replica, request latency, queue age/backlog, lỗi ứng dụng và chi phí.

**HPA scale đúng không đồng nghĩa hệ thống khỏe.** Khi tăng replica, backend database, queue consumers, connection pool hoặc external API cũng có thể bị quá tải.

## 3. Ba họ metric: resource, custom và external

| Họ metric | Metric gắn với gì? | Metrics API thường dùng | Ví dụ |
| --- | --- | --- | --- |
| **Resource** | CPU/memory của Pod hoặc container | `metrics.k8s.io` qua metrics-server (trong triển khai phổ biến) | CPU utilization 70%, memory averageValue 600Mi |
| **Custom** | Một Kubernetes object (Pods hoặc Object) | `custom.metrics.k8s.io` | HTTP requests/s trên mỗi Pod; QPS gắn với Service |
| **External** | Một tín hiệu không gắn trực tiếp với Kubernetes object | `external.metrics.k8s.io` | Số thông điệp pending của queue; độ dài batch/backlog hệ ngoài |

Ba loại có thể cùng xuất hiện trong **một HPA** nếu adapter hỗ trợ và ý nghĩa các metric được thiết kế đúng.

### 3.1. Resource metrics

`Resource` metric thường chọn `cpu` hoặc `memory` cho các Pod thuộc workload. Với CPU utilization, HPA so với **CPU requests** của Pod; request thiếu hoặc không đúng có thể khiến việc tính target gặp vấn đề. `kubectl top pods` đọc resource metrics theo đường `metrics.k8s.io` nếu metrics-server hiện diện.

**Giới hạn:** `kubectl top` thành công chứng minh resource metrics đang có, **không** chứng minh `custom.metrics.k8s.io` hay `external.metrics.k8s.io` đã hoạt động.

### 3.2. Custom metrics

Custom metric phản ánh dữ liệu riêng của ứng dụng hoặc dịch vụ nhưng được Kubernetes truy vấn **theo một resource trong cluster**:

- `Pods` metric: metric được liên kết với các Pod, HPA tính trên các Pod thuộc target.
- `Object` metric: metric được liên kết với một object cụ thể, ví dụ `Service`, `Ingress` hay resource phù hợp mà adapter hỗ trợ.

Ví dụ:

- `http_requests_per_second` cho từng Pod frontend.
- `inflight_requests` cho một Service.
- `active_sessions` được adapter liên kết với một Kubernetes object.

“Custom” không tự nói metric là Prometheus; nó chỉ mô tả **hình thức Kubernetes API và cách metric gắn với đối tượng**. Nguồn có thể là Prometheus, hệ APM hoặc pipeline khác miễn adapter chuyển đổi đúng.

### 3.3. External metrics

External metric mô tả tín hiệu không cần buộc vào một Pod/Service resource cụ thể, như:

- `queue_messages_ready` của hàng đợi công việc.
- `pending_jobs` của hệ thống ngoài cluster.
- Độ dài backlog trong một stream/partition group.
- Số sự kiện cần xử lý từ một nguồn event bên ngoài.

HPA vẫn có namespace, nhưng metric được cung cấp qua `external.metrics.k8s.io` và thường được lọc bằng **metric label selector** để tránh lấy dữ liệu của hàng đợi/tenant khác.

“External” không nhất thiết nằm ngoài Internet; nó có nghĩa metric **không được đánh chỉ mục bởi Kubernetes object theo kiểu custom metric**. Một metric từ Prometheus chạy trong cluster vẫn có thể được adapter xuất như External.

### 3.4. Một tín hiệu có thể được mô hình hóa nhiều cách

Tổng HTTP requests/s của một Service có thể được xuất như:

- `Object` metric gắn với `Service` và `target.averageValue` chia tải theo replica.
- `Pods` metric với requests/s trên từng Pod.
- `External` metric tổng lưu lượng của một endpoint không gắn resource.

Ba thiết kế tạo **ngữ nghĩa tính replica khác nhau**. Không chọn loại metric chỉ vì adapter tiện trả dữ liệu; chọn theo tín hiệu và đối tượng cần scale.

## 4. Ba API và yêu cầu bộ chuyển đổi phù hợp

### 4.1. Metrics API của Kubernetes

```mermaid
flowchart TB
    HPA["HPA autoscaling/v2"]
    HPA --> RES["metrics.k8s.io"]
    HPA --> CUSTOM["custom.metrics.k8s.io"]
    HPA --> EXT["external.metrics.k8s.io"]
    RES --> MS["metrics-server"]
    CUSTOM --> CA["Custom Metrics Adapter"]
    EXT --> EA["External Metrics Adapter"]
    CA --> STORE["Monitoring / time series / APM"]
    EA --> QUEUE["Queue / Monitoring / event source"]
    CA -. "có thể chung một provider" .-> EA
```

| API group | Tác vụ | Phiên bản thường gặp | Lưu ý |
| --- | --- | --- | --- |
| `metrics.k8s.io` | CPU/memory Pod/node | `v1beta1` | metrics-server thường phục vụ |
| `custom.metrics.k8s.io` | Metrics của Pods/Object | `v1beta1` hoặc `v1beta2` tùy adapter | Phải có custom metrics provider |
| `external.metrics.k8s.io` | Metrics không ràng buộc Kubernetes object | `v1beta1` trong nhiều triển khai | Phải có external metrics provider |

**Không hardcode API version trước khi xem discovery**: adapter có thể đăng ký các phiên bản khác nhau. Một HPA `autoscaling/v2` vẫn dùng metrics API group tương ứng ở bên dưới.

### 4.2. Metrics-server làm được gì và không làm được gì?

Metrics-server thường thu CPU/memory từ kubelet, phục vụ `metrics.k8s.io` để HPA dùng resource metric và `kubectl top` hiển thị mức sử dụng.

Nó **không phải hệ thống time-series đầy đủ** và **không mặc định**:

- Thu HTTP requests/s của ứng dụng.
- Truy vấn message count ở RabbitMQ, Kafka, SQS hay hệ queue khác.
- Xuất metric ứng dụng qua `custom.metrics.k8s.io`.
- Cấp endpoint `external.metrics.k8s.io`.

Nếu HPA dùng custom metric và chỉ cài metrics-server, việc `kubectl top` hoạt động **không giải quyết** lỗi custom metric unavailable.

### 4.3. Adapter thực hiện công việc gì?

Một **metrics adapter/provider** biến yêu cầu dạng Kubernetes thành giá trị có thể dùng để scale:

1. Đăng ký và phục vụ phiên bản Kubernetes metrics API cần thiết, thường qua API aggregation layer/APIService.
2. Nhận truy vấn theo resource, namespace, metric name và metric selector.
3. Ánh xạ thành truy vấn nguồn dữ liệu: Prometheus query, APM backend, queue API hoặc service riêng.
4. Kiểm tra/chuẩn hóa metric name, đơn vị, giá trị, timestamp và thuộc tính series.
5. Trả về `MetricValueList` hoặc `ExternalMetricValueList` theo API contract.
6. Bảo đảm phân quyền, TLS, availability, timeout và tránh lộ metric tenant khác.

**Adapter không tạo ra dữ liệu từ hư không.** Nếu application không instrument/emit, exporter không scrape, Prometheus chưa có series hoặc queue API không được cấp quyền, đăng ký APIService thành công vẫn có thể trả “no metrics”.

### 4.4. Một số hướng triển khai

| Hệ sinh thái | Cách dùng phổ biến | Cần xác minh |
| --- | --- | --- |
| Prometheus Adapter | Chuyển Prometheus series thành custom/external metrics | Adapter rules, seriesQuery, name mapping, metricsQuery, labels, freshness |
| Managed monitoring adapter | Chuyển metric của cloud monitoring/APM sang Kubernetes API | Namespace/tenant mapping, IAM, quotas, API latency |
| Adapter riêng | Tự triển khai custom/external metrics provider | API conformance, TLS, RBAC, rate limit, HA và ownership |
| KEDA | Event-driven scaling qua `ScaledObject`/`ScaledJob` và metrics adapter theo trigger | KEDA operator, triggers/credentials, generated HPA và giới hạn/version |
| Metrics-server | Resource metrics CPU/memory | Không thay thế custom/external provider |

**KEDA không đồng nghĩa mọi custom metric đều được phục vụ bởi cùng adapter**. KEDA dùng cơ chế operator/adapter riêng để expose metric theo các scaler được cấu hình; cần đọc phiên bản và loại trigger. Cũng không nên tự cài thêm provider khi cluster đã có adapter do đội nền tảng quản lý.

## 5. Custom metric loại `Pods`: tải bình quân trên mỗi Pod

### 5.1. Mô hình

Một ứng dụng có 3 replica, adapter trả HTTP requests/s cho từng Pod:

| Pod | Metric `http_requests_per_second` |
| --- | ---: |
| `api-demo-aaa` | 25 |
| `api-demo-bbb` | 35 |
| `api-demo-ccc` | 30 |
| **Trung bình** | **30** |

Nếu HPA đặt `target.averageValue: "20"`, tỷ lệ hiện tại/mục tiêu là 30/20 = 1,5. Theo công thức tỷ lệ cơ bản, đề xuất:

```text
desiredReplicas = ceil(currentReplicas * currentAverage / targetAverage)
                = ceil(3 * 30 / 20)
                = ceil(4.5) = 5
```

Đây là tính toán minh họa **trước** tolerance, missing metrics, `minReplicas`/`maxReplicas` và behavior policies.

### 5.2. Manifest HPA `Pods` metric

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: api-demo-hpa
  namespace: apps
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: api-demo
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Pods
      pods:
        metric:
          name: http_requests_per_second
        target:
          type: AverageValue
          averageValue: "20"
```

Đây là **manifest minh họa**; không apply nếu chưa có `apps/Deployment/api-demo` và adapter phục vụ metric `http_requests_per_second` cho Pod của Deployment đó.

Ý nghĩa:

- `scaleTargetRef` trỏ tới workload cần thay replicas.
- `metrics[].type: Pods` chọn kiểu metric liên kết Pod.
- `pods.metric.name` phải khớp **metric được adapter công bố**.
- `target.type: AverageValue` là mục tiêu **trung bình trên mỗi Pod**.
- `averageValue: "20"` mang đơn vị của metric (ở đây requests/s); Kubernetes không tự biết business semantics.
- HPA muốn giữ khoảng 20 requests/s/Pod, trong giới hạn 2–8 replicas.

### 5.3. Metric selector là nhãn metric, không phải selector Pod

```yaml
metrics:
  - type: Pods
    pods:
      metric:
        name: http_requests_per_second
        selector:
          matchLabels:
            route: checkout
      target:
        type: AverageValue
        averageValue: "15"
```

`metric.selector.matchLabels.route` lọc **metric series/nhãn do adapter expose**. Nó **không tự sửa** `Deployment.spec.selector` hoặc chọn Pod chỉ có nhãn `route=checkout`.

Cần đảm bảo series theo từng Pod được nối đúng resource identity, nhãn `route` tồn tại ở metric và adapter chấp nhận label selector. Nếu nhãn/series mapping sai, adapter có thể trả rỗng, nhiều series không mong muốn hoặc metric không đại diện đúng workload.

### 5.4. Yêu cầu đối với metric Pods

- Có metric cho **các Pod thuộc target**, với tên và scope phù hợp.
- Giá trị nên mô tả tải đo được trong một cửa sổ ổn định, không phải counter tích lũy không reset.
- Với requests/s, backend Prometheus thường cần tính **rate**, không đưa thẳng raw counter tổng `http_requests_total` làm requests/s.
- Mapping giữa Pod label/UID và series phải nhất quán khi rollout thay Pod.
- Adapter phải trả timestamp/value mới, không giữ series đã biến mất mãi.
- Nên hiểu cách HPA xử lý metric thiếu ở Pod vừa tạo hoặc Pod chưa ready trước khi thiết kế scale down.

## 6. Custom metric loại `Object`: tín hiệu gắn với một resource

### 6.1. Khi nào dùng Object metric?

Thay vì lấy requests/s **cho từng Pod**, một bộ đo có thể xuất **tổng lưu lượng** cho một Service `checkout`. HPA `Object` trỏ tới Kubernetes object đại diện cho hệ thống đang được đo.

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-object-hpa
  namespace: apps
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Object
      object:
        describedObject:
          apiVersion: v1
          kind: Service
          name: checkout
        metric:
          name: total_requests_per_second
        target:
          type: AverageValue
          averageValue: "40"
```

**Điều kiện:** Service `apps/checkout` và Deployment `apps/checkout` phải tồn tại; adapter phải expose `total_requests_per_second` như **custom Object metric của Service** tương ứng. Chỉ tạo Service không tự tạo metric.

### 6.2. `Value` khác `AverageValue` ở Object

- Với `type: Value`, HPA so **giá trị tổng của object** với target và dùng tỷ lệ để điều chỉnh từ số replica hiện tại.
- Với `type: AverageValue`, HPA coi tổng tín hiệu được chia theo số replica, đưa ra số replica phù hợp với **mức tải cho một replica**.

Giả sử 3 replicas, tổng requests/s của Service là 240, target `AverageValue: "40"`:

```text
desiredReplicas ≈ ceil(total_requests_per_second / target_per_replica)
                = ceil(240 / 40) = 6
```

Nếu dùng `Value: "120"` với cùng tín hiệu 240 ở 3 replicas, phép tính tỷ lệ cơ bản là:

```text
desiredReplicas ≈ ceil(3 * 240 / 120) = 6
```

Hai ví dụ tình cờ ra cùng số nhưng **ngữ nghĩa target khác**. Hãy chọn `AverageValue` nếu mục đích là ngân sách tải **mỗi replica**. Không dùng một tổng counter không reset để đại diện throughput tức thời.

### 6.3. Chú ý Object không nhất thiết là scale target

`describedObject` là **đối tượng metric được đo**, có thể là Service. `scaleTargetRef` là **workload bị đổi replicas**, thường Deployment. Hai tham chiếu có vai trò khác nhau và phải cùng nằm trong scope/namespace API phù hợp.

Một Adapter object metric có thể cần mapping tới Service/Ingress/Kubernetes resource cụ thể. Không giả định mọi adapter hỗ trợ mọi kind chỉ vì API `Object` tồn tại.

## 7. External metric: số công việc còn lại trong hệ thống ngoài

### 7.1. Một ví dụ queue backlog

Một nhóm worker kéo thông điệp từ queue `checkout`. Metric `queue_messages_ready` trả tổng **120** message đang chờ. Mỗi worker được kỳ vọng xử lý backlog khoảng **25 message** ở thời điểm đo, nên số worker gợi ý:

```text
desiredReplicas = ceil(totalQueueDepth / targetAveragePerReplica)
                = ceil(120 / 25)
                = 5
```

Đây là ví dụ cơ bản cho External `AverageValue`. Thiết kế mục tiêu thực tế phải xem throughput mỗi worker, **tuổi message**, SLO xử lý, giới hạn hệ downstream, ack/retry và cách metric được thu.

### 7.2. Manifest HPA External metric

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-queue-hpa
  namespace: apps
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-worker
  minReplicas: 1
  maxReplicas: 12
  metrics:
    - type: External
      external:
        metric:
          name: queue_messages_ready
          selector:
            matchLabels:
              queue: checkout
        target:
          type: AverageValue
          averageValue: "25"
```

Manifest chỉ minh họa: phải có `apps/Deployment/checkout-worker` và **external metrics adapter** trả metric `queue_messages_ready` với selector `queue=checkout`. Tên queue trong selector là nhãn metric **do adapter tạo/chuẩn hóa**, không tự kiểm tra tên queue ở cloud broker.

### 7.3. External `Value` và `AverageValue`

| Target | Ý nghĩa | Phép tính minh họa |
| --- | --- | --- |
| `Value` | So sánh giá trị metric **tổng** với một mục tiêu tổng và điều chỉnh tương đối từ replicas hiện có | 3 replicas; metric 120; target 100 ⇒ `ceil(3×120/100)=4` |
| `AverageValue` | Mục tiêu tải bình quân **mỗi replica** khi metric phản ánh tổng công việc | Metric 120; target 25/replica ⇒ `ceil(120/25)=5` |

Với queue depth, `AverageValue` thường dễ hiểu khi mục tiêu là “mỗi worker nên có khoảng N message đang đợi”. Nhưng điều này **không mặc định đúng** cho rate, latency percentile hoặc metric đại diện một lượng không chia theo số worker.

### 7.4. Khi queue depth đơn thuần chưa đủ

Queue có 120 message có thể không đáng lo nếu workers xử lý 1.000 message/s; cũng có thể rất nghiêm trọng nếu mỗi message cần 5 phút. Xem thêm:

- Arrival rate / processing rate; message age và SLA/SLO.
- Thời gian startup của Pod và thời gian tạo kết nối broker.
- Cơ chế lease/visibility timeout, ack/nack, retry/dead-letter.
- Số partition/concurrency tối đa; có thể 20 replicas nhưng queue chỉ có 4 partition.
- Hệ database/API downstream có chịu được nhiều worker đồng thời không?
- HPA phản ứng chậm hơn tốc độ đột biến đến mức nào; cần buffer/capacity dự phòng không?
- Làm sao scale down không cắt ngang một công việc đang xử lý?

HPA biết metric và target, không tự hiểu hệ thống queue. Cần kết hợp termination grace period, graceful shutdown, readiness, idempotency và backpressure.

## 8. KEDA và các hệ event-driven scaling

### 8.1. Vì sao KEDA thường xuất hiện trong chủ đề external metrics?

KEDA là một hệ thống event-driven autoscaling hỗ trợ nhiều trigger từ queue, stream, database, monitoring hoặc các dịch vụ khác. Tùy kiến trúc/phiên bản, KEDA operator tạo/quản lý HPA và metrics adapter phục vụ external metrics mà HPA yêu cầu.

Mô hình logic:

```mermaid
flowchart LR
    TRIGGER["Queue / Event source"] --> SCALER["KEDA Scaler"]
    SO["ScaledObject (nếu KEDA được cài)"] --> OP["KEDA Operator"]
    OP --> HPA["HPA do KEDA quản lý"]
    HPA --> API["External Metrics API"]
    SCALER --> API
    HPA --> DEP["Deployment / scaleTarget"]
```

Đây là sơ đồ khái niệm, không khẳng định mọi trigger của KEDA đều dùng cùng đường dữ liệu hoặc cùng cách scale-to-zero.

### 8.2. KEDA không làm mất yêu cầu metrics pipeline

- Phải có ScaledObject/trigger được cấu hình đúng theo nguồn dữ liệu.
- Credential/IAM/secret cần quyền tối thiểu để đọc queue metric.
- Metric name, selector, giá trị và target phải phù hợp.
- APIService/adapter/operator phải khỏe và có version tương thích.
- Không tự tạo thêm **một HPA độc lập** trên cùng scale target nếu KEDA đã tạo và quản lý HPA đó; hai controller có thể tranh `spec.replicas`.
- Scaling từ 0 bằng KEDA (nếu hỗ trợ và được cấu hình) là một cơ chế điều khiển bổ sung; HPA Kubernetes thông thường **không tự bật scale-to-zero** chỉ vì metric là External.

### 8.3. Khi nào chọn HPA + adapter hay KEDA?

| Tình huống | HPA + adapter | KEDA |
| --- | --- | --- |
| Monitoring đã có metric Pods/Object/External chuẩn, quản trị rõ | Có thể là lựa chọn đơn giản hơn | Không bắt buộc |
| Queue trigger có nhiều nguồn đã hỗ trợ sẵn | Cần adapter/query phù hợp | Có thể thuận tiện nhờ scalers |
| Quản lý controller/CRD bổ sung hạn chế | Tận dụng platform adapter hiện hữu | Cần phê duyệt thêm operator/CRDs |
| Muốn scale-to-zero trên workload có thể thức dậy theo event | Không giả định HPA mặc định làm được | Đánh giá KEDA trigger/activation nếu sản phẩm hỗ trợ |
| Đội nền tảng đã chuẩn hóa HPA/adapter | Giữ quy trình hiện hữu | Chỉ thêm nếu có yêu cầu rõ |

**Không có khuyến nghị cài đặt KEDA trong lab này**. Người học chỉ cần hiểu vai trò một bộ chuyển đổi cung cấp External Metrics API và trách nhiệm của operator nếu hệ thống dùng KEDA.

## 9. HPA tính replica như thế nào khi có nhiều metric?

### 9.1. Công thức tỷ lệ cơ bản

Với metric biểu diễn giá trị trung bình trên mỗi Pod:

```text
desiredReplicas = ceil(currentReplicas × currentMetric / desiredMetric)
```

Ví dụ: 4 replicas, CPU utilization hoặc custom Pods metric đang ở mức 80 so với target 50:

```text
ceil(4 × 80 / 50) = ceil(6.4) = 7 replicas
```

Các phép tính trên chưa tính tolerance, Pod chưa có metric, scale policies và giới hạn replicas.

### 9.2. Các loại target không hoán đổi cho nhau

| Metric source | Target thường dùng | Bài toán |
| --- | --- | --- |
| `Resource` CPU | `Utilization.averageUtilization` | CPU usage / CPU request |
| `Pods` custom | `AverageValue.averageValue` | Metric trung bình mỗi Pod |
| `Object` custom | `Value.value` hoặc `AverageValue.averageValue` | Giá trị gắn object, tổng hoặc chia per replica |
| `External` | `Value.value` hoặc `AverageValue.averageValue` | Tín hiệu tổng ngoài Kubernetes |

Không dùng `Utilization` cho queue depth hay custom metric Pods vì HPA không có “requests của queue metric” tương tự CPU requests.

### 9.3. Nhiều metric: đề xuất replica lớn nhất

Khi HPA khai báo nhiều mục trong `spec.metrics[]`, nó tính đề xuất riêng và chọn số replica **lớn nhất** theo logic của controller, trước giới hạn/behavior.

Ví dụ:

- Custom requests/s đề xuất 5 replicas.
- External queue backlog đề xuất 7 replicas.
- Resource CPU đề xuất 4 replicas.

Kết quả cơ bản là **7**, rồi áp giới hạn min/max, tốc độ scale và stabilization.

**Lưu ý khi thiếu metric:** Nếu một metric không thể chuyển thành đề xuất và các metric có dữ liệu lại gợi ý scale **down**, HPA có thể **bỏ qua scale down** để tránh hạ capacity trong lúc thiếu tín hiệu. Nếu metric hợp lệ gợi ý scale **up**, HPA vẫn có thể scale up. Đừng dựa vào một metric bị lỗi mà hy vọng hệ thống luôn scale down như dự kiến.

### 9.4. Tolerance và scaling behavior

HPA thường bỏ qua điều chỉnh rất nhỏ quanh target (mặc định tolerance controller thường ở khoảng **10%**, tùy cấu hình phiên bản/control plane). Có thể cấu hình behavior:

```yaml
# Trích đoạn spec của HPA autoscaling/v2
spec:
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
        - type: Percent
          value: 100
          periodSeconds: 60
      selectPolicy: Max
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
```

Đây là **trích đoạn**, không phải HPA đầy đủ. Ý nghĩa:

- `scaleUp` giới hạn mức tăng replicas theo cửa sổ thời gian.
- `scaleDown.stabilizationWindowSeconds` giúp tránh giảm replicas do dao động metric ngắn.
- `minReplicas/maxReplicas` vẫn giới hạn tổng số replicas.
- Những lựa chọn mặc định và các tính năng mở rộng có thể khác theo Kubernetes version/cấu hình; xác minh thực tế từ HPA object và controller settings.

### 9.5. Tránh vòng lặp phản hồi không mong muốn

Một metric “requests/s mỗi Pod” thường giảm khi tăng Pod (nếu load balancing đều). Nhưng một metric **CPU tổng của một job batch cố định** hoặc **backlog tăng khi consumers báo retry** có thể tạo vòng lặp phản hồi sai:

- Scale up làm tăng concurrent DB connections, gây timeout.
- Retry làm queue backlog lớn hơn; HPA scale thêm, tạo thêm retry.
- Scale down quá nhanh cắt ngang công việc chưa ack.
- Metric latency bị ảnh hưởng bởi hệ downstream mà tăng Pod không giải quyết được.

Chọn metric có tương quan hữu ích với năng lực xử lý và kiểm chứng bằng load test **được phê duyệt** ở staging.

## 10. Thiết kế metric đúng: tên, đơn vị, độ mới và nhãn

### 10.1. Counter, gauge và rate

| Dạng số đo | Ví dụ | Cách dùng an toàn |
| --- | --- | --- |
| Counter tích lũy | `http_requests_total` | Thường chuyển thành **rate** trong cửa sổ có ý nghĩa |
| Gauge | `queue_messages_ready` | Có thể dùng trực tiếp nếu biểu diễn backlog hiện tại |
| Duration/latency | `request_duration_seconds` hoặc histogram | Phải xác định aggregation/percentile và tác dụng của scale |
| Derived metric | `requests_per_second` | Xác minh query, window, units, missing series và label filtering |

Một counter tích lũy thường tăng mãi theo thời gian. Nếu HPA scale dựa trên raw total, replicas có thể tăng bất hợp lý dù QPS hiện tại giảm.

### 10.2. Metric phải có scope đúng tenant/workload

Trên external metric, `metric.selector` có thể mang:

```yaml
metric:
  name: queue_messages_ready
  selector:
    matchLabels:
      tenant: checkout
      queue: priority
```

Tất cả nhãn phải được adapter mapping đúng. Nếu adapter bỏ qua selector hoặc trả tổng queue của toàn tổ chức, HPA một tenant có thể scale theo tải của tenant khác. Đây là **vấn đề vừa về tính đúng đắn vừa về bảo mật**.

### 10.3. Không xem metric bị mất là số 0

“Metric không có dữ liệu” khác với “queue rỗng”. Nếu monitoring scrape thất bại, external API timeout hoặc series mất nhãn sau rollout, adapter có thể trả lỗi/rỗng. Nếu hệ thống tự thay thiếu dữ liệu bằng 0, HPA có thể đề xuất scale down sai.

Một bộ chuyển đổi an toàn cần chính sách rõ cho:

- Data timestamp và freshness.
- Không tìm thấy metric/series.
- Dữ liệu NaN, negative hoặc overflow.
- Duplicate series hoặc nhiều queue match cùng selector.
- Lag giữa nguồn dữ liệu và adapter.
- Authentication, rate limit và connection timeout.
- Tập hợp metric theo Pod mới tạo/Pod cũ đã bị xóa.

### 10.4. Scrape và reconcile interval

Metric lấy mẫu mỗi phút có thể không phù hợp queue bùng nổ trong vài giây. Nhưng tăng tần suất vô hạn làm tăng tải lên monitoring, adapter, API aggregation và broker.

Phải đánh giá end-to-end: nguồn cập nhật metric → exporter/scraper → store/query → adapter → HPA sync → workload replica update → Pod scheduling/startup → xử lý tải. Mỗi bước có độ trễ. Một metric có dữ liệu “mới” nhưng app mất 3 phút để khởi động cũng không đáp ứng đột biến tức thời.

## 11. Điều kiện tồn tại của adapter: APIService, RBAC, TLS và backend

### 11.1. Aggregated APIs phải được phục vụ thực sự

Với các adapter dùng Kubernetes API aggregation, resource `APIService` đăng ký group/version và dịch vụ phục vụ nó. Ví dụ các tên APIService thường thấy:

```text
v1beta1.metrics.k8s.io
v1beta1.custom.metrics.k8s.io
v1beta2.custom.metrics.k8s.io
v1beta1.external.metrics.k8s.io
```

**Không phải tất cả đều phải có**; kiểm tra phiên bản mà adapter thật sự đăng ký. Một cụm có thể chỉ phục vụ một phiên bản custom metrics.

Nếu APIService `Available=False` hoặc HTTP request đến API group thất bại, HPA không thể đọc metric tương ứng dù Prometheus/queue vẫn khỏe.

### 11.2. Hạ tầng adapter cần những gì?

| Phụ thuộc | Lý do quan trọng |
| --- | --- |
| Pod/Service adapter hoặc provider endpoint | Phục vụ requests của API aggregation |
| `APIService.spec.service` và group/version | Gắn API group vào endpoint phù hợp |
| CA bundle/TLS serving certificate | Cho API aggregator xác minh adapter |
| Authentication/authorization | Chặn quyền đọc metric ngoài scope |
| ServiceAccount/RBAC | Adapter xem Kubernetes resources cần thiết; truy vấn source đúng quyền |
| Prometheus/backend/queue credential | Đọc metric thật |
| Định nghĩa mapping/query | Chuyển metric name, resource/namespace/labels sang series |
| Resource requests/limits và HA | Tránh adapter trở thành nút cổ chai khi nhiều HPA polling |
| Observability | Health, errors, latency, stale series, APIService availability |

**Không dùng `insecureSkipTLSVerify` hoặc cấp cluster-admin như cách “sửa nhanh”** một APIService lỗi. Hãy kiểm tra CA, certificates và RBAC đúng theo tài liệu của provider.

### 11.3. Quyền truy cập metric là một ranh giới riêng

Kubernetes authorization có thể giới hạn quyền đọc API groups `custom.metrics.k8s.io` và `external.metrics.k8s.io`. Adapter còn cần quyền đọc metric ở monitoring/broker và có thể phải phân biệt namespace/tenant.

Một người có quyền `get pods` **không tự có** quyền đọc mọi metric hoặc mọi secret của queue. Khi `kubectl get --raw` trả Forbidden, đó là tín hiệu **RBAC**, không nên kết luận nguồn metric lỗi. Yêu cầu quyền đọc cần thiết qua đội nền tảng; không tự cấp cluster-admin.

### 11.4. Controller khác không nhất thiết đọc được adapter

Một adapter có thể phục vụ từ namespace hệ thống nhưng không nhận dữ liệu do firewall/NetworkPolicy egress chặn tới monitoring. Hoặc APIService được đăng ký, Service adapter không có endpoints Ready.

Vì vậy phân tích theo nhiều lớp:

1. APIService group/version có được đăng ký?
2. APIService `Available` và route TLS/Service có hoạt động?
3. Adapter Pod/Service có khỏe?
4. Adapter được quyền và có network đến metric backend?
5. Query mapping/name/selector trả đúng dữ liệu cho resource/namespace?
6. Giá trị/timestamp mới và đơn vị đúng?
7. HPA nhận được metric/conditions phản ánh đúng?

## 12. Lab A: kiểm tra metrics APIs và HPA hiện có — chỉ đọc

Lab A **không tạo** Deployment, HPA hoặc hạ tầng monitoring. Yêu cầu tối thiểu: cluster **dev/lab**, `kubectl` và quyền đọc theo chính sách tổ chức.

### 12.1. Kiểm tra context trước khi truy vấn

Các lệnh minh họa context `kind-lab-k8s`; thay bằng context dev/lab thực tế.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get nodes
kubectl --context=kind-lab-k8s auth can-i list apiservices.apiregistration.k8s.io
```

Nếu không được quyền đọc APIService, không tăng quyền. Bạn vẫn có thể thử discovery được phép hoặc hỏi đội nền tảng kết quả class/provider đã triển khai.

### 12.2. Discovery: resource metrics khác custom/external

```bash
kubectl --context=kind-lab-k8s get apiservices
kubectl --context=kind-lab-k8s get --raw /apis/metrics.k8s.io
kubectl --context=kind-lab-k8s get --raw /apis/custom.metrics.k8s.io
kubectl --context=kind-lab-k8s get --raw /apis/external.metrics.k8s.io
```

Tùy cluster, một hoặc nhiều lệnh có thể trả `NotFound`, `Forbidden` hoặc API unavailable. Đây là **dữ kiện**, không phải lý do tạo APIService mới để có output.

Tìm group/version được công bố; không mặc định có `v1beta2` cho custom hoặc `v1beta1` cho external mà chưa xem discovery.

### 12.3. Đọc APIService đã đăng ký

```bash
kubectl --context=kind-lab-k8s \
  get apiservices -o wide
kubectl --context=kind-lab-k8s \
  describe apiservice APISERVICE_NAME
```

Thay `APISERVICE_NAME` bằng tên **có thật** từ danh sách; có thể là `v1beta2.custom.metrics.k8s.io` hoặc `v1beta1.external.metrics.k8s.io`. Đọc:

- `spec.group`/`version`.
- `spec.service.namespace/name`.
- `status.conditions[Available]` và `reason/message`.
- Chứng chỉ/API aggregator hoặc Service endpoint lỗi nếu condition False.
- Controller/adapter owner theo tài liệu tổ chức.

APIService `Available=True` chỉ xác nhận mức kết nối API aggregation; nó **không chứng minh mỗi metric name và series đều tồn tại**.

### 12.4. Resource metrics có hoạt động không?

```bash
kubectl --context=kind-lab-k8s top nodes
kubectl --context=kind-lab-k8s top pods -A
```

Nếu `kubectl top` thành công, đó là dấu hiệu `metrics.k8s.io` đang phục vụ CPU/memory. Đây chỉ là một **phép kiểm tra resource metrics**. Không ghi “custom/external OK” khi chưa truy vấn hai API khác.

### 12.5. Đọc HPA đang tồn tại trong namespace được phép

```bash
kubectl --context=kind-lab-k8s get hpa -A
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get hpa HPA_NAME -o yaml
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  describe hpa HPA_NAME
```

Chỉ thay `APP_NAMESPACE/HPA_NAME` bằng tài nguyên được cấp quyền đọc. Lưu ý:

- `spec.metrics[].type`: Resource, ContainerResource, Pods, Object hay External?
- `status.currentMetrics[]` có giá trị và tên metric không?
- `status.conditions[]`: `AbleToScale`, `ScalingActive`, `ScalingLimited` và `reason/message`.
- `status.currentReplicas`, `desiredReplicas` và `lastScaleTime`.
- `Events` có báo lỗi lấy metric, giới hạn scaling hay scale target không?

Không giả định mọi HPA có cùng số điều kiện hoặc mọi version/controller dùng cùng reason/message.

### 12.6. Một bảng ghi nhận

| Mức kiểm tra | Giá trị quan sát | Kết luận giới hạn |
| --- | --- | --- |
| Metrics-server/resource API | API group, `kubectl top` | CPU/memory available hay không |
| Custom metrics API | Group/version và APIService health | Có endpoint custom metrics hay chưa |
| External metrics API | Group/version và APIService health | Có endpoint external metrics hay chưa |
| Adapter backend | Provider/version/config owner | Có thể truy vấn metric cụ thể hay chưa |
| HPA status | Type, current/target, conditions | HPA có đọc metric/ra quyết định không |
| Workload status | Replicas/Pod Ready/Pending | Replica mới có chạy được không |
| Application SLO | Latency/error/queue age | Tăng replicas có ích thực không |

**Hoàn thành Lab A** khi bạn phân biệt được “API có đăng ký” với “đã có metric đúng tên/label/timestamp” và “HPA thực sự scale đúng”.

## 13. Lab B: truy vấn **một metric đã có** qua API — chỉ đọc

Lab B cần đội nền tảng xác nhận ít nhất một metric custom hoặc external thật và quyền đọc metric trong namespace lab. **Không tự giả định** các tên metric dưới đây có trên cluster.

### 13.1. Truy vấn Custom Pods metric (ví dụ)

Giả sử adapter đã phục vụ:

- API version `custom.metrics.k8s.io/v1beta2`.
- Metric name `http_requests_per_second`.
- Namespace `autoscaling-metrics-lab`.
- Pod thực có series metric.

Lệnh **mẫu, chỉ dùng khi các điều kiện trên có thật**:

```bash
kubectl --context=kind-lab-k8s get --raw \
  '/apis/custom.metrics.k8s.io/v1beta2/namespaces/autoscaling-metrics-lab/pods/*/http_requests_per_second'
```

Phản hồi thành công có thể là `MetricValueList` với `items[]` chứa `describedObject`, `metricName`, `timestamp` và `value` theo API version. Nếu trả 404/NotFound:

- API version có tồn tại không?
- Namespace hoặc Pod còn tồn tại không?
- Metric name được adapter expose đúng không?
- Series theo resource có mapping/labels phù hợp không?
- Adapter có filter theo tuổi metric dẫn đến không có dữ liệu không?

**Không đưa ra kết luận “adapter lỗi” chỉ từ một tên metric tưởng tượng.**

### 13.2. Truy vấn External metric (ví dụ)

Giả sử đã có `v1beta1.external.metrics.k8s.io` và `queue_messages_ready` được adapter expose trong namespace thử nghiệm:

```bash
kubectl --context=kind-lab-k8s get --raw \
  '/apis/external.metrics.k8s.io/v1beta1/namespaces/autoscaling-metrics-lab/queue_messages_ready?labelSelector=queue%3Dcheckout'
```

`queue%3Dcheckout` là label selector `queue=checkout` đã URL-encode. Tên metric, namespace và label selector phải thay theo nguồn được phê duyệt.

Phản hồi có thể là `ExternalMetricValueList`. Hãy đọc **tên series/labels, value và timestamp** để kiểm tra không vô tình lấy queue khác. Nếu lỗi 403, xem quyền truy cập external metrics API; không tự cấp quyền toàn cluster.

### 13.3. Quan sát metric data, không chỉ HTTP 200

Checklist:

1. Response `kind/apiVersion` đúng theo API.
2. `items[]` có dữ liệu phù hợp, không rỗng ngoài dự kiến.
3. Resource (với custom) hoặc metric labels (với external) thuộc đúng workload/queue.
4. Timestamp không quá cũ so với tốc độ thay đổi tải và tiêu chí nền tảng.
5. `value` có đơn vị đúng: requests/s khác counter tích lũy; queue depth khác message rate.
6. Số series/thứ tự aggregation không làm nhân đôi tổng tải.
7. Nếu Pod mới rollout, mapping không gắn series của Pod đã bị xóa.
8. Không có secrets/credentials được in ra khi thu evidence.

**HPA sẽ không tự giải quyết một query sai.** Cần sửa metric pipeline/adaptor mapping trước khi bật scaling.

## 14. Lab C (tùy chọn): HPA giới hạn replica trên Deployment thử nghiệm

**Chỉ thực hiện nếu** cluster dev/lab đã có adapter khỏe, metric thật phù hợp được đội nền tảng cấp phép, và nhóm có quyền tạo Deployment/HPA trong một namespace riêng. Lab này **không tạo ra nguồn metric**; đặc biệt nginx thuần dưới đây **không tự xuất `http_requests_per_second`**. Nếu thiếu metric phù hợp, **không apply HPA**; dùng Lab A/B và các ví dụ tính toán ở mục 5–9.

### 14.1. Preflight và namespace

Ví dụ context `kind-lab-k8s`, thay bằng cluster lab thật:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get nodes
kubectl --context=kind-lab-k8s get apiservices
kubectl --context=kind-lab-k8s auth can-i create namespaces
```

Chỉ khi namespace chưa tồn tại và được dùng riêng:

```bash
kubectl --context=kind-lab-k8s create namespace autoscaling-metrics-lab
kubectl --context=kind-lab-k8s -n autoscaling-metrics-lab \
  auth can-i create deployments
kubectl --context=kind-lab-k8s -n autoscaling-metrics-lab \
  auth can-i create horizontalpodautoscalers.autoscaling
```

Nếu namespace đã tồn tại, dừng và xác minh owner/resources. Không áp manifest lên namespace có workloads hoặc HPA của người khác.

### 14.2. Tạo Deployment nhẹ làm target

Lưu `metric-demo-deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: metric-demo
  namespace: autoscaling-metrics-lab
  labels:
    app: metric-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: metric-demo
  template:
    metadata:
      labels:
        app: metric-demo
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "20m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "128Mi"
```

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f metric-demo-deployment.yaml
kubectl --context=kind-lab-k8s apply \
  -f metric-demo-deployment.yaml
kubectl --context=kind-lab-k8s -n autoscaling-metrics-lab \
  rollout status deployment/metric-demo --timeout=180s
kubectl --context=kind-lab-k8s -n autoscaling-metrics-lab \
  get deployments,pods -o wide --show-labels
```

**Quan trọng:** Deployment chỉ cung cấp một scale target an toàn với Pod labels ổn định; nó **không có exporter custom metric**. Một HPA `Pods` dùng metric HTTP chỉ chạy nếu monitoring/adapter lab được platform cấu hình trước để cung cấp metric thực cho các Pod này. Không bật scaling dựa trên series giả.

### 14.3. Chọn *một* metric đã được xác nhận

Hai phương án sau **là lựa chọn thay thế**, không apply cùng lúc và **không tạo hai HPA tranh một Deployment**.

**Phương án A — Custom Pods metric đã có:** Lưu `metric-demo-hpa-custom.yaml` và **thay tên metric/target theo kết quả Lab B**:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: metric-demo-hpa
  namespace: autoscaling-metrics-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: metric-demo
  minReplicas: 1
  maxReplicas: 3
  metrics:
    - type: Pods
      pods:
        metric:
          name: REPLACE_WITH_PUBLISHED_PODS_METRIC
        target:
          type: AverageValue
          averageValue: "20"
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
```

Chỉ dùng khi adapter đã xuất **custom Pods metric thực tế cho Pod `metric-demo`**, với đơn vị thích hợp và target `20` được platform duyệt. Đừng để nguyên placeholder.

**Phương án B — External metric đã có:** Lưu `metric-demo-hpa-external.yaml` và thay metric/selector/target theo nguồn thật:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: metric-demo-hpa
  namespace: autoscaling-metrics-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: metric-demo
  minReplicas: 1
  maxReplicas: 3
  metrics:
    - type: External
      external:
        metric:
          name: REPLACE_WITH_PUBLISHED_EXTERNAL_METRIC
          selector:
            matchLabels:
              queue: REPLACE_WITH_APPROVED_TEST_QUEUE
        target:
          type: AverageValue
          averageValue: "25"
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
```

**Phương án B chỉ mô phỏng quyết định scale**. Nginx không phải queue consumer; đừng dùng kết quả này để tuyên bố queue đã được xử lý hoặc throughput tăng. Phải có **test queue/metric được phê duyệt**, không đặt nhãn queue production chỉ để nhìn replica tăng.

### 14.4. Xác nhận metric trước khi apply HPA

Tạo Deployment làm target **chưa đủ**. Trước HPA:

1. Xác nhận adapter API group/version, `APIService Available`.
2. Query đúng metric theo resource/namespace/selector như mục 13.
3. Xác nhận metric trả **series có timestamp mới** cho Pod lab, hoặc External metric trả đúng test source.
4. Kiểm tra target Value/AverageValue và metric units, min/max replicas.
5. Xác nhận không có HPA/KEDA ScaledObject/VPA khác cùng điều khiển target.
6. Đảm bảo quota/resource budget cho tối đa 3 replicas.

Nếu một điều kiện không đạt: **dừng và không apply HPA**, không thay adapter/cluster RBAC để vượt qua lab.

### 14.5. Áp HPA và đọc status

Chọn **chỉ một** trong hai file trên, ví dụ phương án A:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f metric-demo-hpa-custom.yaml
kubectl --context=kind-lab-k8s apply \
  -f metric-demo-hpa-custom.yaml

kubectl --context=kind-lab-k8s -n autoscaling-metrics-lab \
  get hpa metric-demo-hpa -o wide
kubectl --context=kind-lab-k8s -n autoscaling-metrics-lab \
  describe hpa metric-demo-hpa
kubectl --context=kind-lab-k8s -n autoscaling-metrics-lab \
  get hpa metric-demo-hpa -o yaml
kubectl --context=kind-lab-k8s -n autoscaling-metrics-lab \
  get deployment metric-demo -o wide
```

Nếu chọn B, thay tên file ở **hai lệnh apply**, không apply A rồi tiếp tục apply B để “so sánh” khi controller đang chạy.

Kỳ vọng khi metrics pipeline khỏe:

- `status.currentMetrics` có metric cùng type/name với yêu cầu.
- Conditions thường gồm `ScalingActive=True` khi metric hợp lệ và target có thể scale; reason có thể khác tùy controller.
- `currentReplicas`, `desiredReplicas` và target replicas nằm trong `1..3`.
- Deployment controller cố gắng tạo số Pod theo `spec.replicas` được HPA cập nhật.

**Không đảm bảo số replica sẽ thay đổi** nếu metric hiện tại gần target, metric không thay đổi, giới hạn đã chạm hoặc stabilization chặn. Bài lab kiểm tra **pipeline và quyết định**, không yêu cầu tạo tải giả.

### 14.6. Giới hạn kết luận

| Quan sát | Được kết luận | Chưa được kết luận |
| --- | --- | --- |
| HPA object được tạo | API nhận manifest | Adapter có metric hay chưa |
| Metric API trả dữ liệu mới | Adapter có thể phục vụ query cụ thể | HPA đang chọn đúng type/selector |
| HPA `ScalingActive=True` | HPA xử lý metric ở scope hiện tại | Tất cả Pod mới Ready hoặc ứng dụng SLO đạt |
| HPA `desiredReplicas=3` | HPA đang đề xuất 3 replicas theo constraints | Node đủ capacity, queue được xử lý |
| Deployment có 3 Pod Ready | Workload scale-out có thể hoạt động | Load được cân bằng đều, downstream khỏe |
| HPA `<unknown>` | Chưa có dữ liệu đủ trong bảng tóm tắt | Không tự xác định nguồn lỗi nếu chưa xem describe/events |

## 15. Chẩn đoán lỗi custom/external metric

### 15.1. Quy trình từ trên xuống dưới

1. **Đúng context, namespace, HPA?** Ghi `scaleTargetRef`, `spec.metrics[]`.
2. **Target có thể scale không?** Deployment/StatefulSet/CRD `/scale` hợp lệ, controllers và RBAC.
3. **HPA conditions nói gì?** `ScalingActive`, `AbleToScale`, `ScalingLimited`, reason/message và Events.
4. **Metrics API group/version tồn tại không?** Resource hay custom/external? Discovery và APIService.
5. **APIService Available và adapter healthy?** Service endpoints, TLS/CA, RBAC, adapter Pod/namespace.
6. **Metric name/resource/selector đúng không?** So HPA `spec.metrics` với adapter rules và source labels.
7. **Metric data thật có không?** Value, unit, timestamp, duplicates, stale/missing series.
8. **Truy vấn từ HPA và truy vấn tay có cùng scope không?** Namespace, Pod identities, resource name, metric selectors.
9. **Nếu HPA đã scale, Pod vì sao chưa Ready?** Quota, requests, scheduling, image, storage, readiness, CNI.
10. **Sau sửa, kiểm tra lại:** metric API, HPA current metrics/conditions, replicas, application SLO, cost.

### 15.2. Lệnh chẩn đoán chính

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get hpa HPA_NAME -o yaml
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  describe hpa HPA_NAME
kubectl --context=kind-lab-k8s \
  get apiservices -o wide
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get deployments,pods -o wide
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get events --sort-by=.metadata.creationTimestamp
```

Thay placeholders bằng object đã có và được phép đọc. Nếu một metrics API group không tồn tại, yêu cầu platform xác nhận provider thay vì cài adapter mới vào cluster dùng chung.

### 15.3. Bảng triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh |
| --- | --- | --- |
| `kubectl top` hoạt động, custom metric vẫn unknown | Metrics-server chỉ có resource metrics | `custom.metrics.k8s.io` discovery/APIService |
| `FailedGetPodsMetric` | Metric name sai, không có series theo Pod, adapter lỗi | Raw custom metrics API query, Pod IDs/labels |
| `FailedGetObjectMetric` | Object metric không được adapter publish hoặc object sai | `describedObject`, namespace/kind/name, API query |
| `FailedGetExternalMetric` | External API/queue query lỗi hoặc selector không match | APIService, adapter logs, ExternalMetricValueList |
| `APIService Available=False` | Adapter Service/endpoints, CA/TLS hoặc network/RBAC lỗi | `describe apiservice`, provider health |
| APIService Available=True, metric NotFound | Mapping/query/name/labels chưa đúng | Adapter rules và source series |
| Metric có giá trị nhưng HPA không tăng | Gần target/tolerance, `maxReplicas`, behavior | current/target, ScalingLimited, policy |
| HPA đề xuất tăng nhưng Pod Pending | Cluster thiếu node capacity, quota, scheduling/PVC | Deployment/Pod Events, scheduler |
| HPA giảm quá nhanh gây backlog | Target/metric lag, stabilization hoặc downstream bottleneck | Queue age, lag, scaleDown behavior |
| HPA không scale down khi một metric lỗi | Multi-metric error và conservative downscale | `spec.metrics`, Events, current metrics |
| Metrics bị trộn nhiều tenant | Selector/mapping sai, adapter không filter đúng | Metric labels, queue/namespace ownership |
| Metric counter ngày càng tăng, replicas liên tục tăng | Dùng raw counter thay vì rate | PromQL/query và unit/time window |
| Metric đứng yên bất thường | Scraper/adapter stale cache, upstream API lỗi | Timestamp, source health, retry logs |
| Pod rollout xong metric mất | Series mang Pod name/UID cũ | Adapter resource mapping và relabeling |
| HPA và KEDA/HPA khác tranh replicas | Hai autoscaling controllers cùng target | `get hpa -A`, ScaledObject owner, GitOps |
| HPA scale-out nhưng throughput không tăng | DB/queue partition/downstream bottleneck | SLO, concurrency, worker logs, external limits |

### 15.4. Thận trọng với `reason` trong status

Một mẫu status có thể có:

```yaml
status:
  conditions:
    - type: AbleToScale
      status: "True"
      reason: SucceededGetScale
      message: "the HPA controller was able to get the target scale"
    - type: ScalingActive
      status: "False"
      reason: FailedGetExternalMetric
      message: "unable to get external metric ..."
```

Đây là **ví dụ minh họa**, không phải output đầy đủ của một cluster cụ thể. Reason/message khác theo Kubernetes version và nguồn lỗi; hãy ưu tiên **đọc Events và adapter/source logs** thay vì chỉ grep một chuỗi reason.

`status.currentMetrics[]` có thể không đầy đủ hoặc thiếu khi query thất bại. `status.desiredReplicas` là quyết định hiện tại/cũ theo thời điểm reconcile, không phải bằng chứng data plane khỏe.

## 16. Quy trình vận hành: thiết kế một autoscaler an toàn

### 16.1. Định nghĩa metric contract trước

Một “metric contract” nên ghi:

| Thành phần | Nội dung cần có |
| --- | --- |
| Scale target | Namespace/kind/name, workload owner |
| Metric type | Resource, Pods, Object hay External |
| API group/version | Adapter provider và APIService |
| Metric name/labels | Tên, label selector, tenant/queue/workload scope |
| Unit & semantics | Gauge/counter rate, requests/s, jobs, messages, seconds |
| Aggregation | Per Pod, total object/queue, sum hay average |
| Sampling/freshness | Interval, max metric age, failure behavior |
| Target value | Suy ra từ throughput/capacity/SLO, không đặt tùy ý |
| Min/max replicas | Node capacity, ngân sách và giới hạn downstream |
| Scale behavior | Stabilization/cooldown, tốc độ tăng/giảm |
| Ownership & RBAC | Platform adapter, monitoring, queue credentials |
| Validation | Adapter API query, HPA status, load test/SLO, rollback |

Không viết metric vào HPA trước khi có **nguồn xuất metric được kiểm chứng**. Tên metric mang tính mô tả chưa đủ để hợp đồng này thành đúng.

### 16.2. HPA khác Cluster Autoscaler/Node Autoscaler và VPA

| Hệ thống | Thay đổi điều gì? | Tương tác cần xét |
| --- | --- | --- |
| **HPA** | Số Pod replicas trên scale target | Pod mới có thể Pending nếu thiếu node |
| **Node autoscaler/Cluster Autoscaler** | Năng lực node theo Pod pending/capacity rules | Độ trễ bổ sung node, quotas, disruption |
| **VPA** | Gợi ý/điều chỉnh resource requests/limits theo mode | Có thể xung đột khi đồng thời điều khiển cùng tín hiệu CPU/memory với HPA |
| **KEDA** | Điều khiển scaling theo event/trigger, thường thông qua HPA được quản lý | Không tạo HPA độc lập tranh scale target |
| **Scheduler** | Chọn node cho Pod theo requests, taints/affinity, volumes | Không tự thay Pod replicas |

HPA dùng custom/external metric vẫn cần **resource requests đúng** để Pod được schedule. Nếu CPU requests quá thấp hoặc memory limits gây OOM, scale-out không bảo đảm phục hồi.

### 16.3. Bảo mật metric pipeline

- Adapter phải dùng TLS hợp lệ với Kubernetes API aggregation.
- Không chia sẻ credentials queue/monitoring trong HPA YAML, chat, log hoặc status message.
- Áp ServiceAccount/IAM ít quyền và kiểm tra namespace/tenant isolation.
- NetworkPolicy/firewall cho phép adapter tới đúng source, không mở toàn bộ egress.
- Sanitization metric labels tránh leak tên khách hàng, account ID hay dữ liệu nghiệp vụ.
- Không dùng APIService `insecureSkipTLSVerify` để bỏ qua chứng chỉ.
- Audit người được phép sửa HPA target, metric selector và ngưỡng min/max.

### 16.4. Rollout và rollback

1. Tạo nguồn metric ở staging, xác minh value/timestamp/selector.
2. Đọc APIService và adapter health, test raw API query.
3. Xác nhận target workload có `/scale` và đủ node/quota cho maxReplicas.
4. Áp HPA với min/max/behavior bảo thủ, không chạy load test production không phê duyệt.
5. Quan sát HPA Events, replicas, Pod readiness, latency/error/queue age và cost.
6. Nếu scaling không phù hợp, rollback trong **source of truth** (GitOps/Helm) theo change process; tránh chạy `kubectl scale` liên tục khi HPA vẫn quản target.
7. Kiểm tra sau rollback: replica ổn định, workload khỏe, HPA/adapter metrics không lỗi và downstream phục hồi.

Không xóa HPA của production để tự do “scale tay” nếu chưa có kế hoạch vận hành. Khi có HPA quản `spec.replicas`, lệnh scale thủ công có thể bị reconcile ngược.

## 17. Cleanup lab có điều kiện

Nếu đã thực hiện Lab C, đọc trước các tài nguyên trong namespace:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n autoscaling-metrics-lab \
  get deployments,hpa,pods,services
kubectl --context=kind-lab-k8s get namespace autoscaling-metrics-lab
```

**Chỉ khi** `autoscaling-metrics-lab` được tạo riêng cho bài, không chứa workload/dữ liệu của người khác và có quyền xóa:

```bash
kubectl --context=kind-lab-k8s delete namespace autoscaling-metrics-lab
```

Xóa namespace sẽ yêu cầu xóa **mọi resource namespaced** bên trong. Nếu namespace dùng chung, không xóa namespace; chỉ dọn Deployment/HPA do lab tạo và đã xác minh owner. Namespace cleanup không xóa APIService, metrics adapter, KEDA, Prometheus hoặc hàng đợi ngoài Kubernetes; những resource này **không được bài tạo**.

Khi chỉ làm Lab A/B (chỉ đọc), **không có tài nguyên lab cần dọn**. Không “dọn” HPA sẵn có hoặc ServiceAccount/Secret của adapter.

## 18. Bài tập tình huống

### Bài 1 — Metrics-server có đủ không?

`kubectl top pods` trả CPU/memory thành công, nhưng HPA dùng `type: Pods` metric `http_requests_per_second` ghi `<unknown>`. Nêu vì sao metrics-server chưa đủ và những API/adapter/source nào cần kiểm tra.

### Bài 2 — Chọn type cho metric

Cho ba tín hiệu: CPU utilization của Deployment, requests/s của từng Pod, và số message tồn trong queue ngoài cluster. Chọn `Resource`, `Pods` hay `External`, nêu target thích hợp và adapter tương ứng.

### Bài 3 — Phép tính Pods AverageValue

HPA có 4 replicas, metric bình quân 75 requests/s/Pod và target 30. Tính desiredReplicas theo công thức cơ bản, sau đó giải thích `maxReplicas=8`, tolerance và behavior có thể thay đổi kết quả thực tế ra sao.

### Bài 4 — External Value và AverageValue

Queue depth 150, số replica hiện tại 3. So sánh số replica đề xuất khi dùng `External.target.Value=100` với `AverageValue=30`. Giải thích mục tiêu “tổng” và mục tiêu “trên mỗi replica”.

### Bài 5 — Object metric gắn Service

Service `checkout` có QPS tổng 240; HPA target Deployment cùng tên, `Object AverageValue=40`. Số replica cơ bản là bao nhiêu? Tại sao `describedObject` không đồng nghĩa `scaleTargetRef`?

### Bài 6 — Metric label selector bị sai

External adapter có series `queue_messages_ready{queue="orders"}` nhưng HPA filter `queue=payments`. Dự đoán symptom và hướng xử lý. Vì sao đổi target sang 0 không giải quyết được việc selector không khớp?

### Bài 7 — Counter không phải rate

Một adapter trả raw `http_requests_total` tăng liên tục thay vì requests/s. Vì sao replicas có thể tăng sai? Đề xuất query rate/window, kiểm tra unit và rollout labels.

### Bài 8 — Metric bị mất khi dùng nhiều metric

HPA có CPU đề xuất scale down từ 6 xuống 4, external queue metric trả lỗi. Có được bảo đảm HPA scale down không? Vì sao logic conservative với missing metrics quan trọng?

### Bài 9 — APIService Available nhưng không có data

`v1beta1.external.metrics.k8s.io` báo `Available=True`, nhưng raw API trả empty series. Liệt kê các kiểm tra source, mapping, selector, namespace/tenant, timestamp và auth.

### Bài 10 — HPA tăng nhưng Pod vẫn Pending

HPA `desiredReplicas=8`, Deployment chỉ có 4 Pod Ready và 4 Pod Pending. Liên hệ resource requests, taints/affinity, scheduler, node autoscaler, CSI/PVC và quotas. Vì sao không thể chữa bằng việc tăng maxReplicas lên 20?

### Bài 11 — KEDA quản lý HPA

Cluster có `ScaledObject` của KEDA tạo HPA cho worker. Một developer tạo thêm HPA external metric nhắm cùng Deployment. Phân tích rủi ro controller tranh replicas và đề xuất ownership/source of truth.

### Bài 12 — SLO và queue age

Hai queue đều có 100 message. Queue A xử lý mỗi message 20ms; queue B xử lý mỗi message 30s. Có nên đặt cùng target AverageValue? Cần đo throughput, backlog age, partition limit, downstream capacity và graceful shutdown như thế nào?

### Bài 13 — Thiết kế adapter contract

Viết một bản contract cho `queue_messages_ready`: API group/version, metric name, labels, namespace scope, đơn vị, metric freshness, auth, failure policy, min/max replicas, SLO và owner. Đề xuất kiểm thử negative khi queue/metric unavailable.

### Bài 14 — Runbook production

Tổ chức gặp lỗi `FailedGetExternalMetric` sau khi nâng metrics adapter. Viết runbook gồm context, HPA spec/status/Events, APIService conditions, adapter Service/TLS/RBAC, metric source/selector, rollout rollback và xác minh latency/queue age. Không dùng cluster-admin hay `insecureSkipTLSVerify` để sửa nhanh.

## 19. Ghi nhớ trọng tâm và tài liệu tham khảo

- **Resource metrics** (CPU/memory) thường đi qua `metrics.k8s.io` và metrics-server; **custom** qua `custom.metrics.k8s.io`; **external** qua `external.metrics.k8s.io`. Có resource API không chứng minh hai API còn lại hoạt động.
- **Custom metric** gắn với Kubernetes Pods/Object; **external metric** không cần gắn resource và thường đại diện queue/backlog/event source.
- **Adapter/provider là bắt buộc khi HPA cần metric ngoài resource metrics**; adapter phải có API group/version, metric source, mapping, TLS/RBAC và dữ liệu mới.
- **`Pods` thường dùng AverageValue**, `Object` và `External` có `Value` hoặc `AverageValue`; phải hiểu đơn vị/tổng/per-replica trước khi đặt target.
- **Nhiều metrics** dẫn tới quyết định dựa trên đề xuất scale lớn nhất, nhưng lỗi metric có thể làm HPA tránh scale down.
- **HPA đổi replicas, không tự cấp node**; scheduler, node autoscaler, CSI/storage và app readiness là các ràng buộc độc lập.
- **Không coi `kubectl top`, APIService Available hay HPA created là chứng minh autoscaling end-to-end**. Đọc raw metric, currentMetrics, HPA conditions, workload replicas và SLO.
- **Metric selector là selector của metric series**, cần lọc đúng queue/tenant/workload, tránh scale theo dữ liệu sai.
- **KEDA** có thể cung cấp event-driven scaling và external metrics nhưng vẫn cần data source/credential/controller phù hợp; không tạo HPA tranh scale target do KEDA quản lý.
- **Vận hành an toàn:** giới hạn min/max replicas, không tạo tải/cloud queue vô cớ, không sửa adapter/CRDs/RBAC cấp cluster trong lab, có monitoring và rollback.

### Tài liệu tham khảo

- [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)
- [Kubernetes — HorizontalPodAutoscaler API v2](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/horizontal-pod-autoscaler-v2/)
- [Kubernetes — Resource Metrics Pipeline](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/)
- [Kubernetes — Aggregation Layer](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/apiserver-aggregation/)
- [Kubernetes — APIService](https://kubernetes.io/docs/reference/kubernetes-api/cluster-resources/api-service-v1/)
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Configure Default CPU Requests and Limits](https://kubernetes.io/docs/tasks/administer-cluster/manage-resources/cpu-default-namespace/)
- [Kubernetes — Pod Scheduling](https://kubernetes.io/docs/concepts/scheduling-eviction/)
- [Prometheus Adapter — Kubernetes Metrics APIs](https://github.com/kubernetes-sigs/prometheus-adapter)
- [KEDA — Concepts](https://keda.sh/docs/latest/concepts/)
