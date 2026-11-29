# Kiểm chứng mở rộng theo tải và cân bằng độ tin cậy với chi phí trong Kubernetes

## Mục tiêu học tập

Tự động mở rộng (**autoscaling**) không đơn giản là quan sát số Pod tăng khi có nhiều request. Một hệ thống chỉ thực sự mở rộng hiệu quả khi **duy trì mục tiêu độ tin cậy dưới tải thực**, tránh mở rộng ngoài tầm kiểm soát, giảm tài nguyên khi tải hạ nhiệt và không làm chi phí tăng vượt lợi ích. Để đánh giá, cần nhìn đồng thời **load, độ trễ, lỗi, số replica, khả năng cấp node, mức dùng CPU/memory, thời gian khởi động và ngân sách**.

Bài thuộc chương **Tự động mở rộng** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Nội dung nối kiến thức Pod, Deployment, Service, networking, scheduling, resource requests/limits, HPA và vận hành theo **trạng thái mong muốn**: controller quyết định số replica mong muốn, còn scheduler, kubelet và dataplane phải đưa những replica đó vào trạng thái sẵn sàng thực tế.

Sau bài này, bạn có thể:

1. Phân biệt **HPA**, **Vertical Pod Autoscaler (VPA)**, **node autoscaler** và giải pháp event-driven như KEDA; không xem chúng là cùng một loại điều khiển.
2. Giải thích công thức đề xuất replica của HPA, nguồn metric, tác dụng của CPU requests, `minReplicas`/`maxReplicas`, stabilization windows và scaling policies.
3. Xây dựng một **giả thuyết có thể kiểm thử**: ở tải cụ thể, HPA tăng replica, giữ lỗi/độ trễ trong SLO và giảm tài nguyên sau khi tải giảm.
4. Thiết kế kiểm thử tải theo các giai đoạn baseline → ramp-up → burst → steady → ramp-down → recovery, có giới hạn và rollback.
5. Đọc `HPA.status`/conditions, Deployment rollout, Pod readiness, Events, `kubectl top`, EndpointSlice và tình trạng node để phân biệt **đã scale** với **đã phục vụ tốt**.
6. Đánh giá trade-off giữa replica tối thiểu, phản ứng trước burst, spread/HA, resource requests, giới hạn node pool và chi phí.
7. Thực hành với namespace lab: Deployment có resource requests, HPA `autoscaling/v2`, Job tạo tải có giới hạn thời gian, đo kết quả và dọn dẹp an toàn.
8. Lập runbook chẩn đoán HPA không scale, Pod Pending, node thiếu capacity, oscillation, scale-down chậm và lỗi latency dù replica đã tăng.

## 1. Định nghĩa thành công: mở rộng để bảo vệ trải nghiệm, không chỉ tăng số Pod

### 1.1. Bốn tín hiệu cần theo dõi đồng thời

| Góc nhìn | Metric thực tế | Câu hỏi ra quyết định |
|---|---|---|
| **Tải (demand)** | RPS, request concurrency, queue depth, job lag, bytes/s | Bao nhiêu công việc đến? Thay đổi nhanh hay có quy luật? |
| **Độ tin cậy (reliability)** | Success rate, 5xx/timeout, p95/p99 latency, queue age, availability | Người dùng có nhận kết quả đúng trong SLO không? |
| **Năng lực phục vụ (capacity)** | Ready replicas, CPU/memory per Pod, node allocatable, scheduling delay | Có đủ backend khỏe và chỗ để tạo thêm không? |
| **Chi phí (cost)** | Pod resource requests, node-hours, LB/network/storage, idle capacity | Đổi thành độ tin cậy tốt hơn có đáng phần chi phí tăng không? |

Một Deployment tăng từ 2 lên 8 replicas nhưng 6 Pod `Pending` vì node thiếu CPU **không tạo thêm năng lực xử lý tương ứng**. Ngược lại, CPU metric giảm sau khi tăng Pod nhưng lỗi HTTP 5xx vẫn tăng do database quá tải cũng không phải thành công.

### 1.2. Autoscaling là một chuỗi vòng điều khiển

~~~mermaid
flowchart LR
    Load["Tải client / queue"]
    Pod["Pod đang phục vụ"]
    Metric["Metrics API / adapter<br/>CPU, memory, custom, external"]
    HPA["HorizontalPodAutoscaler"]
    Deploy["Deployment / scale subresource"]
    Schedule["Scheduler"]
    Node["Node capacity / node autoscaler"]
    Ready["Readiness + EndpointSlice"]
    Load --> Pod
    Pod -.->|"đo usage"| Metric
    Metric --> HPA
    HPA -->|"desired replicas"| Deploy
    Deploy -->|"tạo Pod"| Schedule
    Schedule -->|"chọn node"| Node
    Node -->|"Pod chạy"| Ready
    Ready -->|"backend phục vụ"| Load
~~~

Đây là sơ đồ logic: autoscaler không trực tiếp gửi request tới Pod hay tự biến một Pod Pending thành Ready. Sự thay đổi replica phải đi qua scheduler, node resources, image pull, startup, readiness, network policy và Service routing.

### 1.3. Mở rộng ngang và mở rộng dọc

**Horizontal scaling:** tăng/giảm số Pod replica (ví dụ 2 → 4). Phù hợp dịch vụ có thể chạy đồng thời nhiều bản sao, có cơ chế phân phối request/partition/queue đúng.

**Vertical scaling:** điều chỉnh CPU/memory requests/limits cho Pod/container để một bản sao có năng lực khác, nhưng có thể dẫn đến restart/recreate Pod hoặc thay đổi theo khả năng in-place resize của cluster. Không tự động thêm backend song song.

**Node scaling:** tăng/giảm số machine/node để có nơi chạy Pod. Có thể xảy ra sau HPA khi có Pod không schedule được, nhưng độ trễ tạo node và quota hạ tầng khác với độ trễ tăng replica trong Deployment.

### 1.4. Kết quả nghiệm thu phải là hành vi đầu cuối

Một thử nghiệm có ý nghĩa cần ghi:

~~~text
Giả thuyết:
  Khi RPS tăng đến mức thử nghiệm đã định,
  HPA tăng số replica trong khoảng phản ứng cho phép;
  ít nhất N Pod Ready và Service có backend;
  p95 latency và tỷ lệ lỗi vẫn trong ngưỡng SLO;
  sau khi tải giảm, replica thu hẹp mà không gây dao động liên tục.

Ràng buộc:
  minReplicas, maxReplicas, CPU requests/limits và node pool cap.
  Không làm hỏng dữ liệu hoặc ảnh hưởng namespace/cluster dùng chung.

Phải đo:
  thời điểm bắt đầu tải, metrics timestamps, desired/current/ready replicas,
  Pod scheduling/ready lag, p95/p99, 5xx, node count và chi phí tương ứng.
~~~

Các giá trị `N` và ngưỡng SLO phải đến từ ứng dụng thật. Một benchmark chỉ chứng minh `kubectl get hpa` có con số khác ban đầu **không** chứng minh SLO.

## 2. Các cơ chế autoscaling và trách nhiệm của từng bộ điều khiển

| Cơ chế | Đối tượng được chỉnh | Tín hiệu thường dùng | Điều kiện cần | Giới hạn/rủi ro |
|---|---|---|---|---|
| **HPA** | `scale` của Deployment/StatefulSet hoặc resource có scale subresource | CPU/memory, custom metrics, external metrics | Metrics API/adapter, workload có thể scale, resource requests phù hợp với CPU utilization | Không tự thêm node; scale chậm do metrics/readiness, giới hạn min/max. |
| **VPA** | CPU/memory requests/limits theo mode và phiên bản | Lịch sử/cấu hình mức dùng container | VPA components/CRDs được cài, policy cho workload | Có thể restart/evict Pod; tác động denominator của HPA CPU utilization. |
| **Cluster Autoscaler** | Kích thước node group | Pod Pending không schedule được và cơ hội giảm node | Node groups/cloud provider integration, quotas, đúng requests/constraints | Node scale-up mất thời gian; PDB/affinity/volumes có thể cản scale-down. |
| **Karpenter** hoặc node provisioner tương đương | Tạo/hợp nhất/thay node theo constraints | Pod unschedulable và chính sách consolidation | Controller/NodePool/NodeClass, cloud support và policy | Không phải thành phần mặc định; consolidation/termination cần bảo vệ SLO. |
| **KEDA** hoặc event-driven autoscaler | Thường sinh/quản lý HPA từ event/queue/external signals | Queue lag, message count, stream offsets, jobs | KEDA đã cài, ScaledObject/auth/metric adapter phù hợp | Semantics scale-to-zero/activation có cold-start, secret access và metric freshness. |

Không mặc định cluster nào cũng có VPA, KEDA, Karpenter, Cluster Autoscaler hoặc custom metrics adapter. **HPA API là thành phần Kubernetes**, nhưng CPU/memory metrics cần một **resource metrics pipeline** (thường Metrics Server). Nếu không có nguồn metric, đối tượng HPA vẫn có thể tồn tại nhưng không đưa ra quyết định đúng.

### 2.1. Tránh những thay đổi cạnh tranh cùng một đích

Nếu HPA đang quản lý `Deployment.spec.replicas` qua scale subresource, thao tác `kubectl scale` hoặc một GitOps controller liên tục áp `spec.replicas` cứng có thể tạo hành vi “kéo co”. Không sửa replicas bằng tay để chữa HPA khi chưa xác định nguồn quản trị.

Tương tự, VPA tự động đổi requests CPU trong khi HPA dùng **CPU utilization % of requests** có thể khiến hai vòng điều khiển tác động lẫn nhau. Một số tổ hợp được thiết kế phối hợp, nhưng cần chọn **metric HPA không xung đột**, VPA mode và version phù hợp; không đơn giản bật cả hai và hy vọng ổn định.

### 2.2. Chuỗi độ trễ phản ứng

Khi traffic tăng:

~~~text
Tải tăng
 -> metrics được scrape/thu thập và hiện lên Metrics API
 -> HPA controller tính desired replicas theo vòng đồng bộ
 -> Deployment controller tạo Pod mới
 -> Scheduler chọn node / node autoscaler tạo node nếu thiếu
 -> Image pull, init containers, startup & readiness probes
 -> EndpointSlice và Service dataplane có backend Ready
 -> Traffic được phân phối, latency/lỗi có thể giảm
~~~

Nếu mỗi bước mất vài giây hoặc lâu hơn, tải tăng đột ngột có thể khiến hệ thống **quá tải trong cửa sổ scale-up**. HPA phản ứng sau khi thấy tín hiệu, nên các dịch vụ rất nhạy latency cần baseline capacity, warm capacity hoặc dự báo/queue buffering đúng cách.

## 3. Cách HPA quyết định replica

### 3.1. Công thức nền tảng

Với một metric đơn giản, HPA thường dựa trên tỉ số:

\[
\text{desiredReplicas} =
\left\lceil
\text{currentReplicas}
\times
\frac{\text{currentMetricValue}}{\text{desiredMetricValue}}
\right\rceil
\]

Ví dụ **minh họa**: 3 replica, CPU utilization hiện tại 80% trong khi mục tiêu 60%:

\[
\left\lceil 3\times\frac{80}{60}\right\rceil = 4
\]

Đây là phép tính ý tưởng, **không phải cam kết HPA luôn scale ngay lên 4**: HPA còn xét tolerance, missing metrics, Pod chưa Ready, min/max, behavior policies, stabilization và metrics khác.

### 3.2. `averageUtilization` đo tỷ lệ dựa trên CPU request

Với metric resource CPU:

~~~yaml
metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 60
~~~

Tỷ lệ utilization được tính dựa trên **CPU usage so với CPU requests** của những container/Pod đủ điều kiện theo semantics HPA; không phải “60% của số CPU vật lý toàn node”.

Ví dụ:

| CPU request mỗi Pod | CPU usage đo được | CPU utilization xấp xỉ |
|---|---|---|
| 100m | 60m | 60% |
| 100m | 90m | 90% |
| 500m | 90m | 18% |

Thay requests mà không đổi workload có thể làm tỷ lệ utilization đổi mạnh và dẫn tới số replica mong muốn khác. Nếu Pod thiếu CPU request ở container cần xét, HPA resource-utilization có thể không tính được metric đúng; vì thế cần khai báo requests đầy đủ và phù hợp.

Nếu một workload có nhiều container, sidecar có thể ảnh hưởng tín hiệu tính tổng CPU của Pod. Một số trường hợp có thể chọn metric `ContainerResource` để theo dõi container cụ thể nếu HPA version/metrics pipeline hỗ trợ, nhưng cần chuẩn hóa tên container và kiểm thử khi đổi Pod template.

### 3.3. `minReplicas` và `maxReplicas` là rào chắn đầu tiên

~~~yaml
spec:
  minReplicas: 2
  maxReplicas: 8
~~~

`minReplicas` giữ mức capacity nền; `maxReplicas` chặn số replica vượt trần. Trong API/cluster phổ thông, HPA với scale-to-zero **không phải mặc định**: `minReplicas` thường ít nhất 1, còn các tình huống cho phép 0 phụ thuộc feature support, metric type và giải pháp autoscaler. Đừng lấy một ví dụ KEDA scale-to-zero rồi suy HPA CPU chuẩn luôn scale xuống 0.

Trần 8 replicas là **trần Pod do HPA đề xuất**, không phải giới hạn chắc chắn của chi phí: node autoscaler, image pulls, network traffic, storage và cloud services đều có chi phí riêng. Ngược lại, HPA có thể đề xuất 8 nhưng node chỉ đủ chạy 4, khiến 4 Pod Pending.

### 3.4. Metrics Server và metric freshness

~~~bash
kubectl top pods -n TEN_NAMESPACE
kubectl -n TEN_NAMESPACE get hpa
kubectl -n TEN_NAMESPACE describe hpa TEN_HPA
~~~

Nếu `kubectl top` báo Metrics API not available hoặc HPA có target `<unknown>`:

- Kiểm tra Metrics Server/metrics API có được vận hành trong cluster không.
- Xem RBAC, node kubelet connectivity/TLS và health của metrics pipeline qua platform admin.
- Kiểm tra workload đã có Pod Ready đủ lâu và CPU requests hợp lệ chưa.
- Custom/external metrics cần adapter tương ứng; Metrics Server **không** tự cung cấp queue depth hay HTTP RPS.

Metrics Server phục vụ **metrics tài nguyên ngắn hạn cho autoscaling**; nó không thay một hệ thống quan sát SLO lịch sử như Prometheus/Grafana/tracing/logging. Một kết quả đo ở `kubectl top` không tương đương dashboard latency p99.

### 3.5. Missing metrics, readiness và tác động tới scale

HPA không coi mọi Pod đều có số liệu tin cậy:

- Pod chưa Ready hoặc vừa khởi động có thể bị xử lý thận trọng khi tính CPU utilization theo các khoảng thời gian khởi tạo.
- Pod thiếu metric không mặc nhiên là CPU=0; HPA có điều chỉnh giả định khác nhau khi dự kiến scale up hoặc scale down để tránh quyết định quá mạnh.
- Khi có **nhiều metric**, HPA thường xét số replica lớn nhất do metric đề xuất; nếu một metric không lấy được và những metric khác đề xuất giảm, HPA có thể **bỏ qua scale down** để an toàn.
- Nếu current/desired ratio gần 1 nằm trong **tolerance** (mặc định phổ biến khoảng 10%, nhưng có thể được cấu hình theo cluster/controller version), HPA có thể không thay replica.

Không lấy một mẫu CPU trong 1 giây và tính replica thủ công rồi kết luận controller “sai”. Phải xem **thời điểm metric, Pod readiness, HPA conditions, min/max và policies**.

### 3.6. HPA conditions cần quan sát

| Condition | Câu hỏi | Ví dụ nguyên nhân bất thường |
|---|---|---|
| `AbleToScale` | Controller có thể lấy thông tin và điều chỉnh scale target không? | Deployment target bị xóa/không có scale subresource hoặc backoff. |
| `ScalingActive` | Có metric hợp lệ để tính scale không? | Metrics Server lỗi, CPU requests thiếu, adapter không trả metric. |
| `ScalingLimited` | Mức replica có bị giới hạn bởi min/max/policies không? | Đã chạm `maxReplicas` khi tải vẫn cao. |

`kubectl describe hpa` còn có Events như `FailedGetResourceMetric`, `FailedComputeMetricsReplicas` hoặc `SuccessfulRescale`, phụ thuộc lỗi/version. Khi metric `<unknown>`, đọc **message và reason thực**, không đơn giản nâng maxReplicas.

## 4. Điều chỉnh tốc độ mở rộng: phản ứng nhanh nhưng không dao động

### 4.1. Vì sao cần stabilization và policies?

Nếu CPU utilization luân phiên 50% → 90% → 40% mỗi khoảng ngắn, một HPA thiếu giới hạn có thể liên tục scale up/down. Mỗi thay đổi kích hoạt tạo/hủy Pod, image pull, JIT warm-up, kết nối database, thay đổi EndpointSlice và có thể cả node scaling. Kết quả là **chi phí churn** và độ trễ không ổn định.

Kubernetes `autoscaling/v2` có cấu hình `behavior` để giới hạn tốc độ thay đổi replica:

~~~yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 0
    selectPolicy: Max
    policies:
      - type: Pods
        value: 2
        periodSeconds: 60
      - type: Percent
        value: 100
        periodSeconds: 60
  scaleDown:
    stabilizationWindowSeconds: 300
    selectPolicy: Min
    policies:
      - type: Pods
        value: 1
        periodSeconds: 60
      - type: Percent
        value: 25
        periodSeconds: 60
~~~

Đây là **trích đoạn để giải thích**, không phải policy khuyến nghị cho mọi workload. Với `scaleUp.selectPolicy: Max`, HPA chọn policy cho phép mức thay đổi lớn nhất trong các policy hiện hành; `scaleDown.selectPolicy: Min` chọn cách thận trọng hơn theo các giới hạn đã cho. Cách làm tròn và số replica thực phải kiểm tra trong cluster.

### 4.2. Stabilization khác cooldown cứng

- `scaleUp.stabilizationWindowSeconds` cho phép xem lại những khuyến nghị gần đây, tránh scale up ngay trước dao động ngắn nếu cấu hình lớn hơn 0.
- `scaleDown.stabilizationWindowSeconds` sử dụng lịch sử đề xuất để tránh giảm sớm sau khi tải vừa hạ; mặc định thường khoảng 300 giây với HPA behavior chuẩn.
- `policies` giới hạn **tốc độ thay đổi replica trong cửa sổ thời gian**, không thay ngưỡng metric.
- `minReplicas` và `maxReplicas` vẫn áp dụng.

**Không** giả định “tải giảm lúc 10:00 thì chính xác 10:05 số Pod giảm”: metrics freshness, readiness, khuyến nghị trong cửa sổ, policy và node autoscaler đều có độ trễ.

### 4.3. Chọn phản ứng theo tính chất tải

| Workload | Scale-up ưu tiên | Scale-down ưu tiên | Vì sao |
|---|---|---|---|
| API có burst ngắn, latency SLO chặt | Duy trì min replicas đủ nóng, phản ứng nhanh nhưng giới hạn trần | Chậm hơn, tránh flapping | Cold start và tăng latency trong lúc chờ Pod mới. |
| Batch worker có queue bền vững | Theo queue lag/backlog, cho phép tăng khi đủ node | Giảm sau khi queue drain và công việc an toàn | Không cần giữ nhiều replica idle nếu có thể resume/retry. |
| Database có trạng thái | Tránh coi replica count là scale thuần stateless | Rất thận trọng theo quorum/replication | Thêm replica có thể tăng replication cost, không tăng write throughput tương ứng. |
| Cron workload có burst dự báo được | Có thể pre-scale theo lịch **nếu đã có cơ chế** | Giảm sau cửa sổ và quan sát | HPA phản ứng sau khi metric tăng, có thể muộn. |
| Service phụ thuộc backend chậm | Cần đo downstream saturation trước khi scale | Tránh tăng số Pod gây thác lũ request | Scale upstream có thể làm backend dễ sập hơn. |

## 5. Độ tin cậy khi autoscale: từ Pod Ready đến SLO

### 5.1. Những thứ phải đúng trước khi tăng replica có ích

- Workload **stateless hoặc có mô hình chia partition/state phù hợp**: nhiều replica không tranh cùng một file/lock duy nhất.
- Service selector, Pod labels, containerPort/targetPort và EndpointSlice đúng.
- Readiness probe chỉ báo Ready khi app đủ khả năng nhận request (không chỉ process đã khởi động).
- Startup probe/liveness probe không kill Pod khi warm-up còn hợp lệ.
- CPU/memory requests phản ánh workload thực, và limits không gây CPU throttling/OOM quá mức.
- Nguồn tải/queue có thể phân phối đều; sticky sessions/hot partitions có thể để một Pod quá tải dù average CPU toàn Deployment thấp.
- Database, cache, message broker, quota đối tác và connection pools chịu được tổng concurrency tăng.
- Node group có quota/capacity, storage/image registry và network có đường scale-out.

**Tăng Pod không giải quyết cổ chai không nằm ở Pod**. Chẳng hạn database chỉ hỗ trợ 100 connections, mỗi Pod mở pool 20 connections; tăng từ 4 lên 8 Pod có thể vượt giới hạn dù CPU app nhẹ hơn.

### 5.2. Phân biệt số replica ở các tầng

| Tên trường/metric | Ý nghĩa thực tế |
|---|---|
| `HPA.status.desiredReplicas` | Số replica HPA muốn tại thời điểm status được reconcile. |
| `HPA.status.currentReplicas` | Số replica hiện tại HPA quan sát qua scale target. |
| `Deployment.spec.replicas` | Trạng thái mong muốn của Deployment do người dùng/HPA/controller khác đặt. |
| `Deployment.status.replicas` | Tổng số Pod do Deployment quản lý theo status (không đồng nghĩa Ready). |
| `Deployment.status.readyReplicas` | Số Pod Ready, chưa phản ánh mọi lớp health/SLO. |
| `Deployment.status.availableReplicas` | Số Pod Available theo readiness và `minReadySeconds`. |
| EndpointSlice ready endpoints | Backend mà Service dataplane thường có thể chọn theo điều kiện phục vụ | 
| Client p95/p99 và errors | Tín hiệu trải nghiệm thực; đây mới là điều kiện nghiệm thu cuối. |

Chỉ nhìn HPA desiredReplicas tăng sẽ bỏ qua câu chuyện Pod `Pending`, `ImagePullBackOff`, readiness failure, thiếu endpoint và lỗi ở ingress/gateway.

### 5.3. Availability, topology và mức tối thiểu

Một replica duy nhất có thể rẻ khi tải thấp nhưng kém chống chịu với node failure/rolling update. Với ứng dụng cần HA, có thể thiết kế:

~~~yaml
spec:
  replicas: 2
  template:
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: checkout-api
~~~

Đây là **trích đoạn Deployment**, minh họa phân tán replica qua node và dùng `ScheduleAnyway` để ưu tiên soft spreading. Nó **không** bảo đảm mỗi replica chắc chắn ở node khác khi số node ít hoặc ràng buộc khác chi phối. Nếu sử dụng `DoNotSchedule` để yêu cầu hard spread, có thể khiến Pod Pending và thúc đẩy node autoscaler khi hạ tầng hỗ trợ.

Với ứng dụng quan trọng:

- `minReplicas` nên được chọn theo HA, mức tải nền và thời gian startup; không tự hạ xuống 1 chỉ để giảm hóa đơn.
- Pod anti-affinity/topology spread và multi-zone phải được cân nhắc với node capacity, chi phí zone và failure domain.
- **PodDisruptionBudget** bảo vệ một số gián đoạn **tự nguyện** theo cơ chế eviction API; nó không chống được node chết, Pod crash hoặc mọi dạng delete.
- Max surge và rollout availability phải phối hợp với HPA để tránh tạo quá nhiều Pod khi cập nhật dưới tải.

### 5.4. Cold start, JVM và autoscaling theo CPU

Với JVM app hoặc image nặng, Pod mới có thể mất đáng kể thời gian để:

1. Được schedule (hoặc chờ node autoscaler).
2. Pull image.
3. Chạy init container.
4. Khởi động JVM/JIT/class loading, tải config/Secret, warm cache, mở database pool.
5. Vượt startup/readiness probes và xuất hiện trong EndpointSlice.

HPA có thể tăng replica sau khi CPU đã cao nhưng Pod chưa Ready, nên **thời gian từ scale request đến Ready** là metric cần đo độc lập. Trong tải tăng đột ngột, buffer/queue, pre-warm, min capacity và dự báo tải có thể hiệu quả hơn việc chỉ hạ CPU target.

### 5.5. CPU tốt chưa chắc latency tốt

Một số ví dụ:

- App I/O bound: CPU chỉ 20%, nhưng request treo vì database; HPA CPU không scale.
- Memory-bound: CPU thấp, heap gần OOM; scale CPU không giúp, còn autoscale memory có thể không làm heap đã giữ giảm nhanh.
- Hot partition: một Pod 100% CPU, ba Pod idle → average CPU thấp hơn target.
- External API rate limit: tăng Pod khiến tổng request vượt quota, số 429 tăng.
- TLS handshake/ingress bottleneck: backend Pod khỏe nhưng edge limit gây 503/latency.

Để bảo vệ SLO, chọn metric **tương quan với saturation và công việc thực** (ví dụ in-flight requests, queue lag, latency-aware custom metric), nhưng cần adapter và design kiểm chứng; không mặc định “CPU utilization 60%” là metric tốt cho mọi ứng dụng.

## 6. Chi phí: tiết kiệm ở cấp node và tài nguyên sử dụng, không chỉ Pod count

### 6.1. Mô hình chi phí đủ rộng

Một biểu thức thực dụng:

\[
C_{\text{total}} =
C_{\text{nodes}} +
C_{\text{storage}} +
C_{\text{network}} +
C_{\text{LB}} +
C_{\text{observability}} +
C_{\text{managed services}} +
C_{\text{other}}
\]

Trong đó chi phí node có thể mô hình hóa theo giờ:

\[
C_{\text{nodes}}=\sum_{i=1}^{n}
\left(\text{node-hours}_i \times \text{unit-price}_i\right)
\]

**Pod replicas không trực tiếp bằng node cost.** Nếu có 4 Pod nhỏ nhưng tất cả nằm trên hai node đã trả phí, tăng thêm 1 Pod có thể chưa làm node bill tăng. Ngược lại, một Pod có resource requests rất lớn hoặc hard topology spread có thể tạo nhu cầu mở thêm node.

### 6.2. Requests là tín hiệu lập lịch và cũng là quyết định chi phí

Giả sử ứng dụng thực dùng 100m CPU nhưng khai báo request `1000m`. Scheduler phải dành dung lượng theo request, có thể làm nhiều Pod Pending sớm hơn và node autoscaler tăng node dù CPU thực tế thấp.

Nếu request quá thấp:

- Pod có thể bị xếp quá dày, gây tranh tài nguyên/CPU throttling/memory pressure.
- HPA average CPU utilization cao “giả” so với request và tăng replica không hợp lý.
- Node scaling trễ vì scheduler nhìn request thấp, trong khi workload vẫn khổ vì usage peak.

Vì vậy phải **right-size requests/limits bằng dữ liệu tải và percentiles**, không chỉ chọn một con số cho đẹp ở manifest.

### 6.3. Baseline capacity đổi lấy khả năng chống burst

| Thiết kế | Lợi ích chi phí | Rủi ro độ tin cậy |
|---|---|---|
| `minReplicas: 1` | Giảm Pod chạy lúc idle | Mất redundancy; request đầu sau burst có thể trễ. |
| `minReplicas: 2` hoặc hơn | Tốn tài nguyên nền | Có replica dự phòng và warm capacity, hỗ trợ rolling update. |
| CPU target thấp hơn | Scale-out sớm hơn, có headroom | Thường nhiều replica/requests hơn, có thể tăng node cost. |
| CPU target cao hơn | Tận dụng Pod hiện tại nhiều hơn | Dễ tăng latency trước khi autoscaler phản ứng. |
| Scale-down stabilization dài | Ít flapping, giữ Pod đã warm | Tốn capacity thêm sau khi tải giảm. |
| Scale-down quá nhanh | Giảm idle nhanh | Churn cao, restart/connection drain, dễ dao động. |
| Hard zone spread | Chống failure-domain tốt hơn khi đủ zone | Có thể cần node ở nhiều zone và khó bin pack. |
| Node consolidation tích cực | Giảm node-hours khi idle | Pod eviction/relocation có thể gây gián đoạn nếu PDB, drain, storage không phù hợp. |

Không có một cấu hình “vừa rẻ nhất vừa tin cậy nhất” cho mọi dịch vụ. Nên xác định **SLO/error budget trước**, rồi tối ưu chi phí dưới các ràng buộc đó.

### 6.4. So sánh hai phương án capacity bằng thời gian thực

Ví dụ tư duy **không gán giá dịch vụ cloud cụ thể**:

~~~text
Phương án TĨNH:
  node count luôn đủ cho peak traffic cả ngày
  node-hours = peak_nodes × hours_per_day

Phương án AUTOSCALING:
  node-hours = baseline_nodes × hours_per_day
             + extra_nodes_during_peak × peak_hours
             + overhead_for_warmup/drain/fragmentation

Điều kiện ra quyết định:
  savings = static_cost - autoscaling_cost - extra_operational_cost
  chấp nhận khi savings > ngưỡng tổ chức
  VÀ error rate/latency/availability vẫn đạt SLO
~~~

Khi tính hóa đơn thật cần lấy dữ liệu billing, instance type/pricing, reserved capacity/spot policy, LB/storage/data transfer, minimum node pool size, utilization thực, node provisioning time và thời gian giữ node khi scale-down. Chỉ nhìn average replica count không đủ.

### 6.5. Chi phí ẩn của autoscaling

Autoscaling còn có thể làm tăng:

- Số kết nối database, Redis, Kafka và external API; có thể cần nâng tier backend.
- Image pulls và traffic registry nếu nhiều Pod cold-start đồng thời.
- Log/metric/tracing volume do nhiều replica và nhiều request.
- Node churn, pod disruption, data transfer qua zone.
- Cache miss và CPU warm-up sau scale-down.
- Chi phí vận hành config/adapter/controller, alert tuning và incident review.

Một chiến lược giảm replica nhanh nhưng tạo nhiều 5xx hoặc cache warm-up đắt có thể **không** tối ưu tổng chi phí kinh doanh.

## 7. Thiết kế bài kiểm thử tải có kiểm soát

### 7.1. Phân biệt load test, stress test và chaos test

| Loại kiểm thử | Mục tiêu | Giới hạn an toàn |
|---|---|---|
| **Load test** | Xác minh hoạt động trong tải thiết kế và SLO | Dùng lưu lượng mục tiêu đã được đồng ý, có thời lượng rõ. |
| **Stress test** | Tìm điểm bão hòa/thất bại và cơ chế phục hồi | Chỉ trên cluster/staging cô lập, có quota và kill switch. |
| **Soak test** | Theo dõi nhiều giờ khi tải ổn định | Cần ngân sách node-hours và backend data phù hợp. |
| **Chaos/failure injection** | Thử node failure, Pod termination, metric outages | Có owner, isolation, runbook và không ảnh hưởng người dùng thật. |

Bài lab ở mục 9 chỉ là **load thử có giới hạn** để nhìn HPA, **không** phải stress test throughput tối đa của cluster.

### 7.2. Những biến phải cố định hoặc ghi lại

- Kubernetes version, node count/node type, CNI/dataplane, StorageClass, autoscaler controllers.
- Container image digest/version, CPU/memory requests/limits và replica min/max.
- HPA metric, target, behavior, metrics collection interval.
- Readiness/startup/liveness probes, rollout strategy và Service/Ingress/Gateway path.
- Backend dependency, data set, connection pool, cache warm/cold state.
- Generator location, concurrency, target RPS, duration, request mix và payload size.
- Bộ đo p95/p99, errors, accepted throughput, resource usage, node-hours.

Nếu chạy hai phương án và thay đồng thời node type, CPU requests, database tier và HPA target, không thể biết thay đổi nào cải thiện SLO hay làm giảm chi phí.

### 7.3. Kịch bản theo giai đoạn

~~~mermaid
flowchart LR
    A["Baseline<br/>tải thấp"]
    B["Ramp-up<br/>tăng có kiểm soát"]
    C["Burst<br/>đỉnh ngắn"]
    D["Steady<br/>giữ tải"]
    E["Ramp-down<br/>giảm về nền"]
    F["Recovery<br/>quan sát scale-down"]
    A --> B --> C --> D --> E --> F
~~~

Khi đo, ghi mốc thời gian bắt đầu/kết thúc từng giai đoạn, tránh chỉ chụp trạng thái cuối. Trong pha burst, các Pod mới có thể chưa Ready; trong pha recovery, HPA có thể giữ replica do `scaleDown.stabilizationWindowSeconds`.

### 7.4. Chỉ tiêu pass/fail

| Kiểm chứng | Điều kiện đạt (điền theo SLO thật) | Khi không đạt |
|---|---|---|
| HPA có metric | `ScalingActive=True` và metrics không `<unknown>` | Kiểm tra Metrics API, requests, adapter. |
| Scale-out | Desired/current tăng khi sustained load đủ mạnh | Kiểm tra target, tolerance, max và metric time window. |
| Pod Ready | Ready replicas theo kịp desired trong budget | Scheduler/node/image pull/probe/tài nguyên. |
| SLO | p95/p99/error rate đúng ngưỡng, tính theo request thực | Cần bottleneck analysis; tăng HPA chưa chắc giải quyết. |
| Node scaling | Nếu vượt node capacity, có cơ chế tạo node đúng thời gian cho phép | Node group min/max, quota, taints/affinity, provisioning. |
| Scale-down | Không flapping, không vi phạm connection drain/availability | Behavior policies, PDB, cooldown và cache warm-up. |
| Cost | Node-hours và dịch vụ phụ trợ nằm trong ngân sách | Right-size requests và giới hạn scale, so với baseline. |

**Không đặt ngưỡng SLO sau khi xem kết quả** chỉ để tuyên bố bài kiểm thử đạt. Các mốc latency, error budget và traffic rate phải được xác định trước, theo ứng dụng và owner.

## 8. Kiến trúc mẫu cho bài kiểm chứng trên cluster lab

### 8.1. Thành phần và mức rủi ro

Trong namespace `autoscaling-lab`:

1. Một Deployment `php-apache` đơn giản sử dụng image của ví dụ HPA chính thức Kubernetes.
2. Một `ClusterIP Service` để Job client gọi workload nội bộ.
3. Một `HorizontalPodAutoscaler` `autoscaling/v2` theo CPU với `minReplicas: 1` và `maxReplicas: 4`.
4. Một `Job` có deadline và số Pod client giới hạn, chạy request trong thời gian ngắn, sau đó dừng.
5. Metrics Server và cluster autoscaling **nếu môi trường đã có**, không tự cài/chỉnh các controller cluster-wide.

~~~mermaid
flowchart LR
    Job["Job load-client<br/>hết hạn sau thời gian giới hạn"]
    Svc["Service php-apache<br/>ClusterIP:80"]
    App["Deployment php-apache<br/>1–4 replicas"]
    HPA["HPA autoscaling/v2<br/>CPU target"]
    MS["Metrics Server"]
    CA["Node autoscaler (nếu có)"]
    Nodes["Nodes"]
    Job --> Svc --> App
    App -.-> MS --> HPA
    HPA -->|"scale"| App
    App --> Nodes
    Nodes -.->|"capacity khi Pod Pending"| CA
~~~

**Không chạy bài này trên production/shared cluster** nếu chưa có phép thử tải được phê duyệt. Dù `maxReplicas=4`, tải vẫn có thể ảnh hưởng node, Metrics Server, network và backend khác. Chỉ triển khai trong cluster thực hành cô lập với CPU/memory quota và thời lượng giới hạn.

### 8.2. Điều kiện tiên quyết

- `kubectl` dùng đúng kubeconfig/context; đủ quyền namespace lab/Deployment/Service/Job/HPA.
- Cluster đã có **resource metrics API** hoạt động; nếu không có, bài học vẫn thực hành được phần manifest, nhưng HPA CPU không thể kiểm chứng đầy đủ.
- Có ít nhất đủ capacity chạy Pod workload và Job client; có thể **không có** node autoscaler ở cluster mini.
- Có quyền đọc metrics/Pod/Events theo phạm vi được cấp, không tự thay RBAC/Pod Security.
- Image `registry.k8s.io/hpa-example` có thể được pull. Image ví dụ phục vụ demo HPA, **không phải template security-hardening cho production**.
- Không có request thật của người dùng, database và dữ liệu nhạy cảm trong namespace lab.

### 8.3. Kết quả cần đo trước khi thao tác

Ghi bảng baseline:

| Chỉ số | Trước tải | Trong tải | Sau tải |
|---|---|---|---|
| `HPA current/desired replicas` | ... | ... | ... |
| Deployment `readyReplicas` | ... | ... | ... |
| CPU per Pod và target | ... | ... | ... |
| Pod Pending/Ready thời gian | ... | ... | ... |
| Số node Ready (nếu được phép) | ... | ... | ... |
| Job requests thành công/thất bại | ... | ... | ... |
| Client p95/p99, 5xx (nếu có load tool hỗ trợ) | ... | ... | ... |
| Tổng thời gian node/Pod ở mức tăng | ... | ... | ... |

Lệnh `kubectl top` không có các percentile latency HTTP. Trong bài lab dùng BusyBox, ta sẽ thu **số request thành công/thất bại thô** và HPA transitions; để nghiệm thu SLO thật, phải dùng load generator có histogram/time series và quan sát ingress/app/backend.

## 9. Thực hành an toàn: HPA tăng replica khi có tải rồi giảm lại

### Bước 1 — Xác nhận context, quyền và metrics pipeline

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces

# Nếu có quyền xem APIService:
kubectl get apiservice v1beta1.metrics.k8s.io
~~~

Chỉ tiếp tục nếu đang ở **cluster lab cô lập** và được phép:

~~~bash
kubectl create namespace autoscaling-lab
kubectl auth can-i create deployments.apps -n autoscaling-lab
kubectl auth can-i create services -n autoscaling-lab
kubectl auth can-i create horizontalpodautoscalers.autoscaling -n autoscaling-lab
kubectl auth can-i create jobs.batch -n autoscaling-lab
kubectl -n autoscaling-lab get resourcequota,limitrange
~~~

Nếu không được phép tạo namespace, sử dụng namespace lab được cấp và **đổi namespace trong mọi manifest/lệnh/FQDN**. Nếu metrics API không khả dụng, **không tự cài Metrics Server hoặc chỉnh kubelet TLS trên cluster chung**. Nhờ platform quản trị, hoặc coi đó là điều kiện chưa đạt của bài kiểm chứng.

### Bước 2 — Deployment và Service nội bộ

Lưu file `workload.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: php-apache
  namespace: autoscaling-lab
  labels:
    app: php-apache
spec:
  replicas: 1
  selector:
    matchLabels:
      app: php-apache
  template:
    metadata:
      labels:
        app: php-apache
    spec:
      automountServiceAccountToken: false
      containers:
        - name: php-apache
          image: registry.k8s.io/hpa-example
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
              cpu: 200m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: php-apache
  namespace: autoscaling-lab
spec:
  type: ClusterIP
  selector:
    app: php-apache
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

**Vì sao chọn image này?** `registry.k8s.io/hpa-example` là image PHP/Apache được dùng trong hướng dẫn HPA của Kubernetes, tạo công việc CPU khi nhận request. Nó hữu ích để thấy resource CPU metric thay đổi mà không cần viết workload thật.

Không xem image demo là chuẩn production: các cluster áp Pod Security Restricted, image signing/admission hoặc registry allowlist có thể **từ chối** image này. Khi đó dừng lab hoặc thay bằng image nội bộ đã được platform phê duyệt (với port/probe tương thích); **không hạ chính sách bảo mật** để chạy bằng mọi giá.

Giới hạn CPU/memory nhằm kiểm soát ảnh hưởng của Pod demo, nhưng tổng tải còn tùy node và quota; vì thế phải kiểm tra hạ tầng lab trước.

### Bước 3 — HPA theo CPU

Lưu file `hpa.yaml`:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: php-apache
  namespace: autoscaling-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: php-apache
  minReplicas: 1
  maxReplicas: 4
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
      selectPolicy: Max
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 180
      selectPolicy: Min
      policies:
        - type: Pods
          value: 1
          periodSeconds: 60
~~~

Giải thích:

- `scaleTargetRef` chỉ đến **Deployment đã có** và có scale subresource.
- `averageUtilization: 60` tính theo CPU requests, **không** phải mức dùng 60% CPU node.
- `minReplicas: 1` chỉ hợp với lab; ứng dụng cần HA có thể cần nhiều replica nền.
- `maxReplicas: 4` giữ thí nghiệm trong giới hạn số Pod; không bảo đảm cả 4 Ready nếu node thiếu tài nguyên.
- `scaleUp` cho phép tăng tối đa 2 Pod trong khoảng policy 60 giây, nhưng vẫn chịu công thức metric và trần max.
- `scaleDown` có cửa sổ giữ khuyến nghị 180 giây và giảm tối đa 1 Pod trong 60 giây theo policy, giúp quan sát pha hồi phục.

Một policy đặt ở đây không thay đổi **thời gian thu metrics**, thời gian pull image hay thời gian thêm node.

### Bước 4 — Xem trước, tạo workload và đợi sẵn sàng

~~~bash
kubectl apply --dry-run=server -f workload.yaml
kubectl apply --dry-run=server -f hpa.yaml

kubectl diff -f workload.yaml
kubectl apply -f workload.yaml
kubectl apply -f hpa.yaml

kubectl -n autoscaling-lab rollout status \
  deployment/php-apache --timeout=180s
kubectl -n autoscaling-lab get deployments,services,hpa
kubectl -n autoscaling-lab get pods -o wide
kubectl -n autoscaling-lab get endpointslices \
  -l kubernetes.io/service-name=php-apache
~~~

`kubectl diff` có thể trả exit code `1` nếu có khác biệt, không nhất thiết là lỗi. Nếu cluster có `WaitForFirstConsumer` hay resource constraints khác, manifest này không dùng PVC nên không có bước storage provisioning; nếu Pod vẫn Pending, kiểm tra scheduler/registry/quota.

**Lưu ý GitOps:** file `workload.yaml` có `spec.replicas: 1` để khởi tạo. Sau khi HPA quản lý workload, tránh áp lại manifest có replicas cố định liên tục; quy trình production nên tránh một controller khác thường xuyên ghi đè `spec.replicas` của HPA.

### Bước 5 — Kiểm chứng CPU metrics trước khi tạo tải

~~~bash
kubectl -n autoscaling-lab top pods
kubectl -n autoscaling-lab get hpa php-apache
kubectl -n autoscaling-lab describe hpa php-apache
kubectl -n autoscaling-lab get deployment php-apache \
  -o jsonpath='{.status.readyReplicas}{"\n"}'
~~~

Ngay sau tạo, metric có thể tạm `<unknown>` trong lúc Metrics Server chưa có mẫu hợp lệ. Đợi metrics xuất hiện trước khi kết luận. Nếu lâu vẫn unknown, ghi kết quả và đi theo runbook mục 11, **đừng đẩy tải lớn trong khi thiếu khả năng quan sát**.

### Bước 6 — Tạo Job load có deadline và giới hạn concurrency

Lưu file `load-job.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: php-apache-load
  namespace: autoscaling-lab
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 150
  ttlSecondsAfterFinished: 600
  parallelism: 2
  completions: 2
  template:
    metadata:
      labels:
        app: php-apache-load
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: client
          image: busybox:1.36
          command:
            - sh
            - -c
            - |
              set -u
              end=$(( $(date +%s) + 120 ))
              ok=0
              failed=0
              while [ "$(date +%s)" -lt "$end" ]; do
                if wget -q -T 3 -O /dev/null \
                    http://php-apache.autoscaling-lab.svc.cluster.local/; then
                  ok=$((ok + 1))
                else
                  failed=$((failed + 1))
                  sleep 1
                fi
              done
              echo "successful=$ok failed=$failed"
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 150m
              memory: 64Mi
~~~

Điểm an toàn:

- Job **chỉ gọi ClusterIP trong namespace lab**, không dùng endpoint Internet hoặc production.
- Chỉ tối đa **2 Pod client** và hoàn tất **2 công việc**; mỗi Pod thử trong khoảng 120 giây.
- `activeDeadlineSeconds: 150` là giới hạn thời gian ở cấp Job, kể cả khi Pod chạy lâu; `backoffLimit: 0` tránh retry vô hạn.
- `ttlSecondsAfterFinished` yêu cầu TTL controller dọn Job sau hoàn tất; không bảo đảm tự dọn ngay trong mọi cluster, nên vẫn có bước cleanup rõ ràng.
- CPU/memory limits của load generator giúp giới hạn ảnh hưởng, **không bảo đảm tải luôn đủ để kích hoạt HPA** vì còn node contention và thời gian metrics.
- Tránh tăng đồng thời số client, RPS, `maxReplicas` và mức CPU limit khi chưa có phép thử mới được phê duyệt.

### Bước 7 — Chạy tải và quan sát trong các terminal riêng

Chỉ khi context/namespace được xác nhận là môi trường lab cô lập và metrics hoạt động:

~~~bash
kubectl apply --dry-run=server -f load-job.yaml
kubectl apply -f load-job.yaml
kubectl -n autoscaling-lab get jobs,pods -o wide
~~~

Trong terminal quan sát HPA:

~~~bash
kubectl -n autoscaling-lab get hpa php-apache --watch
~~~

Trong terminal khác, lấy snapshot nhiều lần:

~~~bash
kubectl -n autoscaling-lab top pods
kubectl -n autoscaling-lab get deployment php-apache
kubectl -n autoscaling-lab get pods -l app=php-apache -o wide
kubectl -n autoscaling-lab describe hpa php-apache
~~~

Khi Job hoàn tất hoặc hết deadline:

~~~bash
kubectl -n autoscaling-lab get job php-apache-load
kubectl -n autoscaling-lab logs \
  -l batch.kubernetes.io/job-name=php-apache-load \
  --all-containers=true --prefix=true --max-log-requests=2
kubectl -n autoscaling-lab get events --sort-by=.lastTimestamp
~~~

Lệnh logs dùng label selector để đọc cả hai Pod client. Nếu Job đã được TTL controller xóa, log Pod cũng có thể không còn để truy xuất; phải thu log/metrics trong thời gian thử theo chính sách quan sát của cluster.

**Bằng chứng kỳ vọng nếu tải CPU đủ cao và metrics cập nhật kịp:**

- CPU utilization của target vượt 60% trong một hoặc nhiều kỳ quan sát.
- HPA `desiredReplicas` tăng từ 1, có thể lên 2–4 tùy load/policies.
- Deployment tạo thêm Pod; `readyReplicas` tăng sau khi Pod pass readiness.
- Khi Job kết thúc, CPU giảm; HPA không nhất thiết giảm ngay vì `scaleDown.stabilizationWindowSeconds: 180` và policy giảm 1 Pod/60 giây.

**Không có gì đảm bảo HPA phải chạm 4 replicas.** Nếu tải quá ngắn, CPU thấp hoặc metrics sampling không bắt được spike, một phép thử có thể không kích hoạt. Hãy ghi nhận như một kết quả thử nghiệm, không tùy tiện tăng tải trên môi trường không được phép.

### Bước 8 — Phân biệt trạng thái replica với node capacity

~~~bash
kubectl -n autoscaling-lab get hpa php-apache -o yaml
kubectl -n autoscaling-lab get deployment php-apache -o yaml
kubectl -n autoscaling-lab get pods -l app=php-apache -o wide
kubectl -n autoscaling-lab get events --sort-by=.lastTimestamp

# Nếu được cấp quyền quan sát node:
kubectl get nodes
kubectl top nodes
~~~

Phân loại:

| Quan sát | Kết luận ban đầu |
|---|---|
| HPA desired tăng, Pod Ready tăng | Scale-out đã có tác dụng ở tầng workload. |
| HPA desired tăng, nhiều Pod Pending | Kiểm tra `FailedScheduling`/quota/node provisioning, không đổ lỗi cho HPA formula trước. |
| Pod Running nhưng not Ready | Startup/readiness/probe/backend chưa đủ phục vụ. |
| Ready đủ nhưng request Job lỗi | Kiểm tra Service/EndpointSlice, network và application errors. |
| Node count không đổi trong cluster minikube/kind | Có thể không có node autoscaler; HPA vẫn có thể scale trong capacity sẵn có. |
| Node count tăng sau vài phút | Có node provisioning, cần đo độ trễ và chi phí node-hours. |

### Bước 9 — Quan sát scale-down và tránh kết luận vội

Sau khi Job không còn tạo tải, tiếp tục quan sát HPA/Deployment trong thời gian phù hợp với stabilization:

~~~bash
kubectl -n autoscaling-lab get hpa php-apache
kubectl -n autoscaling-lab get deployment php-apache
kubectl -n autoscaling-lab get pods -l app=php-apache
~~~

HPA có thể giữ số replica cao thêm một thời gian. Nếu số replica không giảm:

- Kiểm tra Job có thực sự hoàn tất/dừng không.
- Metric CPU hiện tại còn vượt target hoặc vẫn chưa đủ metric không.
- Có metric khác trong HPA giữ replica cao không? (Lab này chỉ có CPU.)
- Có scale-down stabilization/recommendation history/policy giới hạn không?
- `minReplicas`/GitOps/scale target có bị thay đổi ngoài bài lab không?

**Đừng force-delete Pod để “chứng minh scale-down”.** Xóa Pod sẽ kích hoạt Deployment tạo lại theo desired state, không tương đương HPA giảm số replica.

### Bước 10 — Dọn dẹp và ghi kết quả chi phí

Kiểm tra đúng context và namespace:

~~~bash
kubectl config current-context
kubectl -n autoscaling-lab get deployment,service,hpa,job,pod
~~~

Chỉ khi namespace `autoscaling-lab` do bạn tạo riêng, không chứa workload/dữ liệu của người khác:

~~~bash
kubectl delete namespace autoscaling-lab
~~~

Không xóa `metrics-server`, node autoscaler, StorageClass, node pool hoặc các resource cluster-scoped dùng chung. Nếu dùng namespace lab được cấp có nhiều người học, chỉ xóa đúng các Deployment/Service/HPA/Job do bạn tạo theo policy; không xóa cả namespace.

**Bảng ghi kết quả:**

| Giai đoạn | CPU target/current | Desired/Ready replicas | Errors/RPS | Nodes Ready | Ghi chú |
|---|---|---|---|---|---|
| Baseline | ... | ... | ... | ... | Metric đã ổn định? |
| Khi Job hoạt động | ... | ... | ... | ... | HPA rescale thời điểm nào? |
| Sau khi Pod mới Ready | ... | ... | ... | ... | Độ trễ từ scale request tới Ready? |
| Job đã dừng | ... | ... | ... | ... | CPU có hạ không? |
| Sau stabilization | ... | ... | ... | ... | Có scale-down ổn định không? |

Phần lab này chỉ kiểm chứng được **một lát cắt HPA CPU với workload demo**. Để kết luận production đạt SLO và hiệu quả chi phí, cần thêm traffic generator có histogram, node-hours/billing, nhiều lần lặp, failure scenarios và baseline so sánh hợp lệ.

## 10. Đánh giá kết quả: mở rộng có thực sự cải thiện độ tin cậy?

### 10.1. Phải đo thời gian phản ứng từng giai đoạn

Đặt các mốc:

~~~text
t0 = traffic bắt đầu tăng
t1 = metric CPU/queue bắt đầu phản ánh tải
t2 = HPA status desiredReplicas tăng
t3 = ReplicaSet/Deployment tạo Pod mới
t4 = Pod mới được schedule
t5 = Pod vượt startup/readiness probes và Ready
t6 = EndpointSlice có backend Ready và request đi tới Pod mới
t7 = latency/errors quay về ngưỡng SLO
~~~

Có thể suy ra:

\[
T_{\text{response}} = t_7 - t_0
\]

\[
T_{\text{pod-ready}} = t_5 - t_2
\]

Không cần một giá trị “chuẩn Kubernetes” cho hai đại lượng đó: chúng phụ thuộc ứng dụng, node autoscaler, mạng, images, dependency và nhịp quan sát. Điều đáng quan tâm là chúng có **đáp ứng SLO và thời gian chịu burst thực** hay không.

Nếu `t2` sớm nhưng `t5` quá muộn: ưu tiên tối ưu **startup, image size, node capacity, init, secrets, probes**. Nếu `t5` sớm nhưng `t7` không cải thiện: điều tra **load balancing, hot partitions, database, queues, proxy hoặc ứng dụng**.

### 10.2. Metric phù hợp với yêu cầu kinh doanh

| Mục tiêu vận hành | Metric mở rộng gợi ý | Metric xác minh kết quả |
|---|---|---|
| HTTP API CPU-bound | CPU utilization, in-flight requests khi có adapter | p95/p99, 5xx, throughput và saturation backend. |
| Worker đọc queue | Queue length, age of oldest message, lag (qua event/custom metric) | End-to-end processing latency, retries, dead-letter count. |
| Batch tính toán | Jobs backlog hoặc task concurrency | Time-to-complete, cost per completed task, error/duplicate rate. |
| Streaming/gRPC | In-flight streams, connection load, custom saturation metric | Stream reset, latency, connection drain và memory. |
| Cache service | Requests, hit/miss, resource usage theo workload | Cache hit ratio, tail latency, origin overload. |
| Database read replica | Query load và replication lag qua controller phù hợp | Read latency, replica lag, consistency, write leader health. |

Không phải mọi metric trên đều được HPA API mặc định cung cấp. **Custom/external metrics cần adapter/controller** tương ứng, cùng xác thực, freshness, monitoring và policy bảo vệ metric khỏi thao túng.

### 10.3. P95/p99 có thể xấu đi khi average CPU giảm

Một ví dụ:

~~~text
Trước scale:
  CPU trung bình 90%, p99 latency 450 ms, error rate 1%

Sau scale:
  CPU trung bình 45%, p99 latency 520 ms, error rate 2%
~~~

Số liệu chỉ minh họa. HPA đã làm CPU trung bình giảm, nhưng **trải nghiệm người dùng xấu đi**. Các nguyên nhân khả dĩ:

- Pod mới mở thêm connection pools làm database hết connection.
- Cache cold-start gây thêm truy vấn vào origin.
- Một backend Pod vẫn nhận phần lớn traffic (sticky sessions/skew).
- LB/Ingress/sidecar proxy throttling hoặc queueing không được quan sát.
- Metrics CPU bình quân che mất một Pod nóng, trong khi một số Pod chưa Ready.

Điều kiện nghiệm thu phải ưu tiên **latency, error budget và dữ liệu ứng dụng đúng**, không tự tuyên bố thành công từ CPU.

### 10.4. Kiểm chứng scale-down không làm mất công việc

Đối với web stateless, khi HPA giảm replica, Pod termination phải cho request đang xử lý có cơ hội hoàn tất trong khoảng grace phù hợp; readiness và connection drain của Service/Ingress phải được phối hợp.

Đối với queue worker, đặc biệt tránh xóa Pod đang xử lý message mà chưa có acknowledgement/retry design. Kiểm tra:

- SIGTERM handling và `terminationGracePeriodSeconds`.
- Readiness phản ánh bắt đầu drain, không nhận công việc mới khi kết thúc.
- Queue visibility timeout, ack/nack, retry budget và idempotency.
- `preStop` là best effort, không bảo đảm chạy khi node chết.
- PDB giới hạn một số voluntary disruptions, **không** thay thế application shutdown semantics.

Một chính sách scale-down giữ Pod lâu hơn có thể tốn thêm tài nguyên, nhưng đôi khi tiết kiệm **nhiều hơn** chi phí incident, retry và dữ liệu lỗi.

### 10.5. Đọc ảnh hưởng tới node cost theo thời gian

Thu thập:

- Node count và node-hours **trước/trong/sau peak**.
- Mức requests đã đặt vào node và mức dùng thực.
- Thời gian node provisioning, draining, consolidation.
- Unscheduled Pod duration, pending reasons và node overprovisioning.
- Chi phí LB/egress/storage/observability phát sinh khi tăng traffic/Pod.

Một số cluster giữ số node tối thiểu cố định, nên HPA thu hẹp từ 4 về 1 Pod **không làm giảm hóa đơn node ngay**. Khi node autoscaler giảm node, điều kiện PDB/topology/local storage/volume attachments và termination grace có thể giữ node chạy lâu hơn.

### 10.6. Ma trận lựa chọn cấu hình

| Cấu hình | Tình huống phù hợp | Điều phải đo lại |
|---|---|---|
| Tăng `minReplicas` | Warm capacity/HA quan trọng, cold start dài | Idle node-hours, availability, rollout success. |
| Hạ CPU target | Scale trước saturation CPU-bound | p99 và replica/node-hours, flapping. |
| Tăng `maxReplicas` | Có bằng chứng cần xử lý thêm request và downstream chịu được | Node quota, DB connections, API limits, total cost. |
| Tăng stabilization scale-down | Bursts liên tiếp, startup đắt, churn | Chi phí giữ Pod, connection drain, burst recovery. |
| Right-size CPU requests | Request đang quá cao/thấp so với usage | Bin packing, scheduling, CPU throttling, HPA ratio. |
| Bật node autoscaler / điều chỉnh node pool | Pod Pending do thiếu node và hạ tầng được phép scale | Provisioning lag, quota, spread, consolidation, cost. |
| Thay CPU bằng queue/custom metric | CPU không tương quan workload | Metric freshness, adapter reliability, queue age/SLO. |

Mỗi chỉnh sửa cần test riêng hoặc theo thí nghiệm có kiểm soát; không thay đồng thời tất cả tham số để “tối ưu nhanh”.

## 11. Runbook: HPA không scale, scale quá chậm hoặc chi phí tăng bất thường

### 11.1. Chẩn đoán theo tầng

~~~mermaid
flowchart TD
    A["Latency/5xx cao hoặc HPA bất thường"]
    B{"Metrics API và<br/>HPA ScalingActive?"}
    C["Metrics Server / adapter,<br/>CPU requests / freshness"]
    D{"Desired replicas có<br/>tăng đúng khi tải tăng?"}
    E["Kiểm tra target, tolerance,<br/>min/max, behavior, metric"]
    F{"Pod mới có<br/>được schedule?"}
    G["Events FailedScheduling,<br/>requests, quota, node autoscaler"]
    H{"Pod đã Ready?"}
    I["Image pull, startup,<br/>readiness, limits, dependencies"]
    J{"Service/client SLO<br/>được cải thiện?"}
    K["Kiểm tra LB/EndpointSlice,<br/>DB, queue, downstream, skew"]
    L["So sánh SLO và chi phí,<br/>cập nhật baseline"]
    A --> B
    B -->|"Không"| C
    B -->|"Có"| D
    D -->|"Không"| E
    D -->|"Có"| F
    F -->|"Không"| G
    F -->|"Có"| H
    H -->|"Không"| I
    H -->|"Có"| J
    J -->|"Không"| K
    J -->|"Có"| L
~~~

Đi từ **nguồn metric** đến **HPA desired**, rồi **Pod scheduling/readiness**, cuối cùng là **request thành công**. Không bắt đầu tăng `maxReplicas` hay hạ CPU target khi vấn đề là database hoặc node quota.

### 11.2. Lệnh đọc từ API

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get hpa
kubectl -n TEN_NAMESPACE describe hpa TEN_HPA
kubectl -n TEN_NAMESPACE get hpa TEN_HPA -o yaml

kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o wide
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
kubectl -n TEN_NAMESPACE top pods
~~~

Nếu có quyền:

~~~bash
kubectl get nodes
kubectl top nodes
kubectl describe node TEN_NODE
kubectl get apiservice v1beta1.metrics.k8s.io
~~~

Chỉ đọc tài nguyên trong phạm vi RBAC; nếu cần logs node autoscaler hoặc Metrics Server ở `kube-system`, nhờ platform/SRE cung cấp bằng chứng thay vì tự thêm quyền.

### 11.3. Bảng lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| HPA target `<unknown>` | Metrics API không có dữ liệu/Pod chưa có sample/adapter lỗi | `kubectl top`, HPA Events, CPU requests và metric freshness. |
| `FailedGetResourceMetric` | Metrics Server hoặc container CPU resource request thiếu | Kiểm tra request mọi container cần xét, Metrics API, namespace. |
| HPA `ScalingActive=False` | Metrics không hợp lệ hoặc không truy cập được | HPA reason/message, Metrics Server/adapter health. |
| CPU tăng nhưng replica giữ nguyên | Trong tolerance, chưa đủ thời gian, `maxReplicas`, metric bình quân thấp | CPU per Pod, target, min/max, behavior, HPA status. |
| HPA desired tăng nhưng Deployment không theo | Scale target sai, reconciliation conflict, GitOps ghi `replicas` | `scaleTargetRef`, Deployment Events, field managers, audit. |
| Deployment tạo Pod nhưng `Pending` | Thiếu CPU/memory/node, quota, affinity/taints, topology | `FailedScheduling` Events, requests, node pool quotas. |
| Node autoscaler không thêm node | Node group cap/quota, Pod không phù hợp shape, taint/affinity/PV constraints | Platform node provisioner logs, unschedulable reason, scaling caps. |
| Pod Running nhưng chưa Ready | Startup quá lâu, probe lỗi, dependency hoặc image config | `describe pod`, logs, init/readiness, resource throttling. |
| HPA chạm max, 5xx vẫn tăng | Max quá thấp hoặc bottleneck ở downstream | Traffic/SLO, backend saturation, node budget, không chỉ tăng max. |
| HPA tăng giảm liên tục | Metric nhiễu, scaleDown quá nhanh, CPU target thiếu ổn định | `behavior`/stabilization, metric sampling và cache warm-up. |
| Scale-down chậm | Stabilization, nhiều metric, missing samples, tải nền | HPA conditions/policies, Job còn chạy, queue lag. |
| Node count không giảm khi Pod giảm | Node autoscaler không có/scale-down bị chặn | Node pool min size, PDB, local storage, affinity, utilization. |
| CPU thấp nhưng latency cao | I/O/DB/network bottleneck, hot partitions | p99, queue, DB connections, individual Pod metrics. |
| OOMKilled sau scale-out | Memory budget/requests hoặc cache/connection pools sai | Container memory usage, `lastState`, limits, image/app behavior. |
| Resource requests làm node cost cao | Requests quá bảo thủ, bin packing kém | Right-sizing, requests vs usage percentiles, topology constraints. |
| Metrics bất thường sau VPA | VPA thay CPU requests, HPA tính % theo denominator mới | VPA mode/updates, requests trước/sau, metric type HPA. |
| Load test gửi request tới production | Sai context/Service URL, Job không scoped | **Dừng thử ngay** theo incident runbook, xác minh nguồn và tác động. |

### 11.4. Khi Metrics Server ngừng hoạt động

Một HPA phụ thuộc CPU/memory resource metrics có thể không nhận được đề xuất mới. Nên chuẩn bị:

1. Baseline `minReplicas` đủ giữ service hoạt động trong ngắn hạn.
2. Alert khi `ScalingActive=False` hoặc target `<unknown>` kéo dài.
3. Metrics Server HA/version support và khả năng kết nối kubelet/authorization.
4. Runbook **manual mitigation có owner** (ví dụ tăng tạm capacity theo phê duyệt) nếu SLO đang bị ảnh hưởng; hiểu rằng HPA/GitOps có thể ghi đè thay đổi.
5. Kiểm tra capacity và chi phí trong lúc metrics outage, không dựa vào HPA như hệ thống giám sát duy nhất.

Không “sửa nhanh” bằng cách tắt kubelet certificate verification trên production vì có thể làm suy yếu bảo mật đường metrics.

### 11.5. Kiểm tra CPU throttling và limit quá thấp

Giả sử một Pod có CPU request 200m, CPU limit 250m, nhưng nhu cầu xử lý spike cần 500m. Dù HPA tăng replica, mỗi Pod có thể thường xuyên bị throttled và latency đuôi cao.

Hướng điều tra:

- Metrics CPU usage (không chỉ utilization %).
- CPU throttling metrics từ container/cgroup hoặc hệ thống giám sát.
- Requests/limits so với process concurrency và thời gian startup.
- Sự khác biệt giữa CPU-bound thực và downstream wait.
- HPA behavior và min capacity.

Đặt CPU limit rất thấp để “tiết kiệm” có thể gây tail latency cao và tăng số Pod/node không đáng. Nhưng cũng không xóa mọi limit mặc định nếu cluster yêu cầu ResourceQuota/LimitRange; phải đánh giá policy và kết quả đo thực.

### 11.6. Scale down dưới tải dài hoặc metric bị thiếu

Nếu HPA dùng nhiều metric (CPU + queue lag), CPU thấp không có nghĩa HPA nên giảm: queue lag có thể vẫn yêu cầu replica cao. Khi một metric lỗi, HPA có thể bỏ qua đề xuất **giảm** từ metric khác để tránh thiếu capacity.

Để xử lý:

~~~bash
kubectl -n TEN_NAMESPACE describe hpa TEN_HPA
kubectl -n TEN_NAMESPACE get hpa TEN_HPA -o yaml
kubectl -n TEN_NAMESPACE get jobs,pods
~~~

Đọc `status.currentMetrics` và `status.conditions`, metric target/adapter Errors và workload logs. Không xóa Job đang xử lý dữ liệu thật để ép giảm replica, và không hạ `minReplicas` nếu làm mất HA.

### 11.7. Chẩn đoán tài nguyên không trở lại mức chi phí nền

| Điều bạn thấy | Khả năng giải thích |
|---|---|
| HPA đã giảm replica, node count vẫn giữ nguyên | Node pool min size; không có autoscaler; consolidation bị chặn; resource fragmentation. |
| Node giảm chậm | Drain grace, PDB, volume detach, node termination policies, cloud cooldown. |
| Replica thấp nhưng bill vẫn cao | Reserved/committed capacity, LB/storage/network hoặc control plane chi phí cố định. |
| Replica tăng nhưng node không tăng | Đủ allocatable trên node cũ; có thể là điều **tốt** cho cost. |
| Node tăng mạnh vì vài Pod | Requests lớn, hard spread/affinity hoặc instance shape không tối ưu. |

Mở rộng tối ưu phải được đánh giá ở **node-hour, chargeback và hóa đơn thực**, không chỉ số Pod.

## 12. Các tình huống quyết định giữa độ tin cậy và chi phí

### 12.1. Tình huống A — API có burst 5 phút vào đầu giờ

Ứng dụng thường xuyên có tải thấp, nhưng đầu mỗi giờ nhận nhiều request trong vài phút. HPA CPU target 70%, `minReplicas: 1`, image nặng và có cold start. Khi CPU tăng đủ để HPA phản ứng, p99 latency đã vượt SLO.

**Các lựa chọn phải đánh giá:**

1. Giữ `minReplicas` cao hơn hoặc một số Pod warm trong cửa sổ dự báo.
2. Tối ưu thời gian startup: image size, init container, JVM warm-up, cache và DB connection pool.
3. Kiểm tra HPA target/behavior để scale-out đủ sớm, nhưng không chỉ chỉnh target khi metric CPU không tương quan latency.
4. Sử dụng queue/buffer nếu request xử lý bất đồng bộ và nghiệp vụ cho phép.
5. Kiểm tra node autoscaler có đủ headroom, quota và khả năng thêm node trước burst không.

**Chi phí cần đo:** thời gian giữ warm Pod/node tăng thêm so với tổn thất do latency, lỗi và cache miss. Nếu burst dự báo được, pre-scaling có thể rẻ hơn việc giữ capacity peak suốt ngày nhưng phức tạp hơn HPA thuần CPU.

### 12.2. Tình huống B — HPA tăng replica nhưng database bị nghẽn

Traffic tăng khiến app Pods tăng từ 2 lên 6. Mỗi Pod mở 30 database connections. Database chỉ chấp nhận một số kết nối giới hạn, nên số timeout tăng.

**Không giải quyết bằng cách tăng `maxReplicas` lên 20.** Cần kiểm tra:

- Connection pools per Pod và tổng connection count.
- Query latency, locks, transactions và database CPU/I/O.
- Load shedding, backpressure và timeout budgets.
- Caching, rate limiting hoặc queue buffering.
- Read/write split/DB scaling nếu kiến trúc cho phép.

Autoscaling app chỉ hữu ích khi bottleneck nằm ở **năng lực phục vụ của app Pods**. Nếu bottleneck chuyển sang database, tăng Pod có thể làm SLO tệ hơn và chi phí cao hơn.

### 12.3. Tình huống C — HPA muốn 10 Pod nhưng node chỉ chạy được 6

HPA desired=10, Deployment tạo Pod, nhưng bốn Pod Pending với Event `Insufficient cpu`. Node autoscaler đã tới max node group hoặc node type không phù hợp với requests.

Hướng xử lý:

1. Xem `kubectl describe pod` và scheduler Events; đừng đoán node thiếu CPU thực khi nguyên nhân có thể là **requests**.
2. Kiểm tra node pool quota, node shape, taints, affinity, topology spread và PV/node affinity.
3. Right-size requests theo dữ liệu thực nếu chúng quá cao, nhưng không hạ bừa để xếp Pod dày hơn.
4. Nâng node group cap/quota **theo ngân sách và phê duyệt** nếu tăng capacity là chính đáng.
5. Nếu latency vẫn cao trước khi node mới Ready, bổ sung warm capacity/buffer và ghi lại node provisioning lag.

**Bài học:** HPA tăng `spec.replicas` không trực tiếp tăng node. Tầng node autoscaler là một vòng điều khiển riêng, chịu giới hạn nhà cung cấp và policy.

### 12.4. Tình huống D — Scale-down tiết kiệm node nhưng gây gián đoạn

Sau peak, HPA giảm replicas; node autoscaler dự định drain một node. Một số Pod đang xử lý request dài hoặc stream chưa hoàn tất, PDB và termination configuration không phù hợp.

Giải pháp:

- Điều chỉnh grace period, readiness/draining và application SIGTERM handling.
- Xem PodDisruptionBudget bảo vệ những voluntary evictions nào và có làm node consolidation bị chặn không.
- Đo stream resets, request retries/duplicates và thời gian drain.
- Chỉ tối ưu scale-down aggressively sau khi đã kiểm chứng không ảnh hưởng SLO.

Phần node-hours tiết kiệm có thể không đáng nếu làm mất session, hoàn tác giao dịch hoặc tăng tần suất incident.

### 12.5. Tình huống E — Queue worker phải xử lý backlog mà không làm phí node

Worker có queue bền vững, CPU thường thấp vì đợi I/O, nhưng backlog tăng. HPA CPU không tạo đủ worker.

Có thể cân nhắc external metric queue lag/message count hoặc KEDA nếu được cài. Trước khi triển khai:

- Xác định throughput per worker và số worker tối đa backend chịu được.
- Định nghĩa activation/cooldown/scale-to-zero nếu phù hợp với độ trễ chấp nhận được.
- Bảo đảm retry/idempotency và visibility timeout của message broker.
- Giới hạn chi phí bằng max replica, node pool cap và backpressure.
- Đo queue age p95/p99, số message xử lý thành công và failed/dead-letter, không chỉ CPU.

HPA CPU, event-driven autoscaling và Job concurrency là **những công cụ với semantics khác nhau**; không scale Job như Deployment bằng tay nếu bộ điều khiển của nó có cách quản lý parallelism/completions riêng.

### 12.6. Tình huống F — Scale Pod xuống nhưng hóa đơn không đổi

HPA giảm từ 6 về 2 replicas, nhưng node pool tối thiểu vẫn gồm ba node và không có điều kiện consolidation nào được thỏa. CPU usage giảm nhưng node-hours không giảm.

Quy trình đánh giá:

- Phân biệt tiết kiệm **CPU/memory idle** với tiết kiệm **tiền thuê node thực**.
- Xem requests và bin packing; node autoscaler có thể không xóa được node nếu Pod còn rải rộng.
- Kiểm tra hard topology, PDB, local volumes và workload quan trọng có ngăn drain.
- So sánh chi phí baseline node pool với mức availability đã cam kết.
- Chỉ hạ node pool min size sau khi đánh giá HA/failure domains, không chỉ vì một biểu đồ CPU thấp.

## 13. Checklist kiểm chứng trước khi đưa HPA vào production

### 13.1. Kết cấu workload và số liệu

- [ ] Đã xác minh workload có thể mở rộng ngang mà không làm hỏng state/transaction.
- [ ] Có `Resource requests` CPU/memory cho containers liên quan, được đo từ tải thật.
- [ ] Đã biết `Metrics Server`/custom adapter/KEDA có mặt, versions và health ownership.
- [ ] HPA `scaleTargetRef` trỏ đúng workload có scale subresource, không bị một controller khác ghi đè replicas.
- [ ] Metric lựa chọn tương quan với bottleneck và SLO, không chỉ là một con số CPU tiện lấy.
- [ ] Có metric timestamps và cảnh báo `ScalingActive=False`, target `<unknown>`.
- [ ] Readiness/startup/liveness probes phản ánh lifecycle ứng dụng và không gây restart loop dưới tải.
- [ ] Service/EndpointSlice/Ingress/Gateway phân phối traffic tới Pod Ready, không chỉ Pod Running.

### 13.2. Giới hạn capacity và HA

- [ ] `minReplicas` dựa trên availability/failure-domain và cold-start budget, không chỉ tối thiểu hóa Pod.
- [ ] `maxReplicas` dựa trên downstream capacity, node quota, connection pool và ngân sách.
- [ ] Scale-up behavior đủ nhanh trong phản ứng SLO; scale-down đủ thận trọng để tránh flapping/gián đoạn.
- [ ] Có node capacity hoặc node autoscaler được cấu hình đúng node group/min/max/taints/affinity/topology.
- [ ] Có kế hoạch xử lý Pod Pending nếu node autoscaler bị lỗi/quota chạm trần.
- [ ] Có PDB/termination/draining phù hợp đối với voluntary eviction và connections dài.
- [ ] Đã tính CPU throttling, memory OOM và cold-start/warm-up.
- [ ] Database, broker, cache, external APIs có capacity và rate limits phù hợp khi số Pod tối đa.

### 13.3. Kiểm thử và observability

- [ ] Đã ghi baseline p95/p99, error rate, RPS, node-hours và số Ready replicas trước thử.
- [ ] Load generator chạy trên môi trường được cấp phép, có namespace, deadline, concurrency cap và kill switch.
- [ ] Đã thử baseline, ramp-up, burst, steady, ramp-down và recovery theo kế hoạch.
- [ ] Đã đo HPA desired → Pod scheduled → Ready → EndpointSlice → SLO recovered.
- [ ] Đã có test failure: metrics unavailable, node cap, app not Ready, downstream bottleneck trong staging nếu được phép.
- [ ] Có dashboard phân biệt Pod CPU usage, utilization theo request, node usage, throttling và metric freshness.
- [ ] Dữ liệu thử không phải dữ liệu nhạy cảm và không gửi request tới production endpoint ngoài kế hoạch.
- [ ] Có kế hoạch revert manifest/GitOps để ngừng thí nghiệm nếu SLO hoặc budget bị vi phạm.

### 13.4. Ngân sách và vận hành

- [ ] Đã so sánh chi phí tĩnh và động bằng **node-hours thực**, không chỉ replica count.
- [ ] Requests phù hợp để scheduler bin pack hiệu quả mà vẫn giữ headroom.
- [ ] Có cost guardrails: namespace quota, `maxReplicas`, node pool cap/budget alerts.
- [ ] Có owner cho HPA settings, node autoscaler, metrics adapter và backend dependency.
- [ ] Biết rõ rollback trách nhiệm và cách dừng tải test, không force-delete Pod production.
- [ ] Có runbook khi Metrics Server/adapter lỗi hoặc HPA chạm trần.
- [ ] Có review định kỳ theo biến động RPS, resource profiles và cloud pricing.

## 14. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Có HPA là Kubernetes tự thêm node.” | HPA thay replica; node autoscaling là controller/hạ tầng riêng. |
| “Replica tăng thì SLO chắc chắn được cải thiện.” | Pod có thể Pending/not Ready hoặc bottleneck nằm ở database/network. |
| “CPU target 60% nghĩa dùng 60% CPU node.” | CPU utilization của HPA Resource thường tính theo CPU requests của workload. |
| “HPA không scale ngay khi CPU vượt ngưỡng là lỗi.” | Metrics sampling, tolerance, readiness, policies và stabilization có thể trì hoãn. |
| “`maxReplicas: 10` bảo đảm có 10 Pod Ready.” | Scheduler, node capacity, image pull, readiness và quota vẫn quyết định. |
| “`minReplicas: 1` luôn rẻ nhất và đủ an toàn.” | Có thể mất HA, tăng cold-start/incident cost, chưa giảm node bill. |
| “Giảm Pod count đồng nghĩa giảm chi phí node.” | Node pool min size, consolidation và các chi phí cố định có thể giữ nguyên. |
| “HPA quan sát mọi metric mà không cần adapter.” | Resource CPU/memory cần metrics pipeline; custom/external metrics cần adapter. |
| “`kubectl top` cho biết p99 latency.” | Metrics Server trả tài nguyên, không thay SLO monitoring. |
| “CPU thấp thì app chắc chắn chưa bão hòa.” | I/O, DB lock, queue hoặc hot partition có thể là bottleneck. |
| “Đặt requests thấp sẽ tiết kiệm tiền mà không có tác dụng phụ.” | Có thể gây packing quá dày, throttling/eviction và HPA ratio sai. |
| “Đặt requests cao giúp HPA an toàn hơn.” | Requests quá cao giảm khả năng bin packing và tăng node cost. |
| “ScaleDown về minReplicas phải xảy ra tức thì khi Job hết tải.” | Stabilization, missing metrics và policies có thể giữ Pod lâu hơn. |
| “CPU memory autoscaling giải quyết cold-start.” | HPA phản ứng sau metric; node/image/JVM warm-up vẫn có độ trễ. |
| “Bật HPA và VPA auto đồng thời luôn tối ưu.” | VPA có thể đổi requests và gây tương tác với HPA CPU utilization. |
| “PDB bảo vệ mọi loại mất Pod.” | PDB chủ yếu tham gia một số voluntary evictions; không cản node failure. |
| “HPA có thể scale bất kỳ Job bằng `scaleTargetRef` như Deployment.” | Job có cơ chế parallelism/completions riêng, cần thiết kế autoscaling phù hợp. |
| “Burst test thành công là đã biết chi phí production.” | Cần đo node-hours/billing, thời gian peak thực và chi phí phụ trợ. |
| “Đã đạt target CPU là đủ kết luận nghiệm thu.” | Phải đo latency/errors, throughput và tính đúng của nghiệp vụ. |
| “Load test có `maxReplicas` thì không thể làm hại cluster.” | Load generator vẫn tiêu thụ CPU/network và có thể ảnh hưởng backend. |
| “Force-delete Pod Pending sẽ làm HPA scale tốt hơn.” | Controller có thể tạo lại Pod Pending nếu nguyên nhân scheduling vẫn còn. |
| “HPA có thể tăng vô hạn khi cần cứu hệ thống.” | `maxReplicas`, quota, node pool cap và provider limits vẫn tồn tại. |

## 15. Câu hỏi tự kiểm tra

1. Vì sao số replica tăng không đủ chứng minh hệ thống đã scale thành công?
2. HPA thay đổi thành phần nào của Deployment, và node autoscaler thay đổi thành phần nào của hạ tầng?
3. Với currentReplicas=3, average CPU utilization=80% và target=60%, công thức cơ bản đề xuất bao nhiêu replica? Vì sao HPA thực tế có thể khác?
4. CPU request `100m` và usage `80m` khác gì với request `400m` và usage `80m` đối với HPA utilization?
5. Vì sao requests quá cao có thể làm node cost tăng dù CPU thực dùng thấp?
6. Khi HPA target hiện `<unknown>`, cần kiểm tra Metrics Server, Pod requests và HPA Events như thế nào?
7. `AbleToScale`, `ScalingActive` và `ScalingLimited` đại diện những nhóm vấn đề nào?
8. `scaleDown.stabilizationWindowSeconds` giải quyết hiện tượng gì, và đánh đổi chi phí ra sao?
9. Vì sao giữ `minReplicas: 2` có thể cần thiết dù một Pod đủ chịu traffic nền?
10. Nếu HPA desired=8 nhưng readyReplicas=3, bạn phân loại và điều tra nguyên nhân ở tầng nào?
11. Node autoscaler không tăng node khi Pod Pending. Những constraints/quota nào có thể ngăn nó?
12. HPA tăng replica nhưng p99 latency xấu đi. Những bottleneck ngoài app Pod cần kiểm tra?
13. Khi nào nên dùng queue lag/event-driven metrics thay vì CPU utilization?
14. Vì sao scale-down worker có thể gây mất/nhân đôi message nếu thiếu graceful shutdown và idempotency?
15. Dùng VPA auto cùng HPA CPU utilization có thể tạo tương tác nào?
16. Tại sao `kubectl top pods` không đủ để nghiệm thu SLO của một API HTTP?
17. Bạn sẽ đo thời gian từ HPA desired tăng đến Pod Ready và đến SLO recovery bằng các mốc gì?
18. Vì sao một Job load với deadline, concurrency cap và namespace riêng an toàn hơn một vòng lặp tải vô hạn?
19. Khi HPA scale xuống 1 Pod nhưng node count không đổi, có chắc hóa đơn cloud sẽ giảm không?
20. Những mục chi phí nào ngoài node-hours phải xem khi tăng replicas?
21. Nếu scale-up rất nhanh mà các Pod không Ready vì image pull chậm, cần tối ưu ở đâu?
22. PDB có giữ cho mọi Pod không bị xóa khi node fail không? Vì sao?
23. Giảm scale-down stabilization làm giảm node idle nhanh hơn có thể tạo rủi ro reliability nào?
24. Đối với dịch vụ có SLA cao và burst đoán trước, khi nào pre-warming tốt hơn CPU-only HPA?
25. Hãy thiết kế một bảng pass/fail kết hợp SLO và cost cho hai phương án HPA target khác nhau; các yếu tố nào phải giữ cố định để so sánh công bằng?

## 16. Tài liệu tham khảo và giới hạn theo phiên bản

Những tài liệu Kubernetes chính thức để đối chiếu với phiên bản cluster thực tế:

1. [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): công thức, tolerance, metrics, behavior và conditions.
2. [Kubernetes — HorizontalPodAutoscaler walkthrough](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/): mẫu `php-apache`, Metrics Server và tạo tải thử.
3. [Kubernetes — Resource Metrics Pipeline](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/): Metrics Server, nguồn CPU/memory và `kubectl top`.
4. [Kubernetes — Configure a HorizontalPodAutoscaler](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): cấu hình `autoscaling/v2` và scaling behavior.
5. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests/limits, scheduling và throttling/OOM.
6. [Kubernetes — Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/): giới hạn tài nguyên và Pod eviction.
7. [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): phân bổ replica và độ tin cậy theo failure domain.
8. [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): PodDisruptionBudget và voluntary/involuntary disruptions.
9. [Kubernetes — Cluster Autoscaler](https://github.com/kubernetes/autoscaler/tree/master/cluster-autoscaler): node group scaling, provider integration và giới hạn.
10. [Kubernetes SIG Autoscaling — Vertical Pod Autoscaler](https://github.com/kubernetes/autoscaler/tree/master/vertical-pod-autoscaler): quyền và tác động điều chỉnh requests.
11. [KEDA — Autoscaling concepts](https://keda.sh/docs/latest/concepts/): event-driven metrics, trigger và scale-to-zero nếu KEDA được cài.

**Phạm vi:** các ví dụ tập trung HPA `autoscaling/v2` và Linux workloads thông thường. Cấu hình default tolerance, HPA controller flags, metrics interval, hỗ trợ VPA in-place resize, KEDA, node provisioner, node pool budgets và các tính năng metrics có thể khác nhau theo **Kubernetes version, cloud provider và controller đã cài**. Không áp dụng thiết lập demo trực tiếp cho production. Hãy xác minh bằng API/resources và tài liệu của phiên bản controller thực tế trước khi thay đổi.

**Ghi nhớ:** autoscaling có giá trị khi **tải tăng → replica Ready tăng → SLO được giữ → chi phí tổng vẫn trong ngân sách**, và khi tải giảm thì hệ thống thu hẹp ổn định mà không làm mất công việc. HPA chỉ điều chỉnh **số Pod mong muốn**; Metrics Server/adapter cung cấp tín hiệu, scheduler/node autoscaler cung cấp capacity và ứng dụng quyết định liệu thêm Pod có thực sự tăng throughput. Luôn kiểm chứng **CPU requests, thời gian từ metric đến Ready, p95/p99, errors, node-hours và ràng buộc backend**, không đánh đồng số replica với độ tin cậy hoặc tiết kiệm chi phí.
