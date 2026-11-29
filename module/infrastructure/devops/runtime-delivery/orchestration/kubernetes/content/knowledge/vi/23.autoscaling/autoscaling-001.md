# Phân biệt tăng số Pod, tăng tài nguyên Pod và tăng số node

> **Chương:** Tự động mở rộng  
> **Bối cảnh:** Kubernetes vận hành theo trạng thái mong muốn: controller tạo và duy trì Pod, scheduler quyết định Pod chạy trên node nào, kubelet thực thi containers, còn hạ tầng cấp năng lực CPU/RAM/storage/network cho node. Khi tải thay đổi, có ít nhất **ba cách mở rộng khác nhau**: tăng **số bản sao Pod**, điều chỉnh **CPU/RAM mỗi Pod**, hoặc tăng **số node của cluster**. Chúng xử lý ba bài toán riêng, có thể phối hợp nhưng không thay thế cho nhau. Tự động mở rộng hiệu quả cần cả metrics, resource requests, scheduling capacity, ứng dụng sẵn sàng nhận tải và guardrails vận hành.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **horizontal scaling (scale out/in Pods)**, **vertical scaling (scale up/down resources của Pods)** và **cluster/node autoscaling (thêm/bớt nodes)**.
2. Xác định controller phổ biến: **HPA**, **VPA** (addon nếu được cài), **Cluster Autoscaler**, các node provisioning/auto-scaling implementations như **Karpenter** hoặc managed platform node autoscaling.
3. Giải thích trường hợp nào dùng thêm Pod, trường hợp nào tăng requests/limits CPU/RAM, trường hợp nào thật sự cần node mới.
4. Mô tả mối quan hệ giữa Metrics API, metrics-server, custom/external metrics adapter, HPA, VPA, scheduler và node autoscaler.
5. Hiểu **request** là cơ sở scheduling, **limit** là ràng buộc runtime; tính HPA CPU utilization dựa trên request chứ không trên CPU limit.
6. Dùng công thức HPA dự kiến số replicas từ target utilization, phân biệt metrics tức thời với trung bình/delayed reconciliation và stabilization.
7. Phân biệt **scale-up Pods** với **việc các Pod mới đã schedule và Ready**.
8. Phân biệt **VPA recommendation** với **resource changes thực tế**, hiểu sự khác biệt giữa Pod recreation và in-place resize tùy phiên bản/hỗ trợ.
9. Hiểu tại sao node autoscaler thường phản ứng với **Pod không thể được scheduler bố trí vì thiếu tài nguyên/cấu hình khả thi**, không đơn giản với “CPU nodes đang cao”.
10. Phân tích xung đột HPA/VPA, PodDisruptionBudget, topology spread, affinity, quota, nodepool taints, cost và scheduling bottlenecks.
11. Thực hành Deployment + `autoscaling/v2` HPA, dùng `kubectl top`, `describe hpa`, `get events` và phát tải trong namespace lab.
12. Kiểm tra VPA và node autoscaler **theo hướng read-only** nếu addon/provider có sẵn, không tự thay nodepool trên cluster dùng chung.
13. Thiết kế autoscaling theo latency/SLO, capacity tests và kế hoạch rollback/giám sát, không chỉ dựa trên một ngưỡng CPU.
14. Chẩn đoán lỗi như HPA `unknown`, `FailedGetResourceMetric`, Pods Pending, `Insufficient cpu`, VPA liên tục evict Pods và nodepool không mở rộng.
15. Lựa chọn chiến lược riêng cho workload stateless, stateful, Jobs, message consumers và ứng dụng có thời gian startup dài.

---

## 1. Ba trục mở rộng: ba câu hỏi khác nhau

Giả sử một API service nhận nhiều request hơn bình thường. Có ba phản ứng:

| Câu hỏi cần giải quyết | Động tác | Thực thể thay đổi | Nhóm cơ chế |
| --- | --- | --- | --- |
| **Một Pod xử lý không kịp, có thể chạy nhiều bản sao song song?** | Tăng `replicas` từ 3 lên 6 | **Số Pod** | Horizontal Pod Autoscaler (HPA), controller scale |
| **Mỗi Pod bị thiếu CPU/RAM hoặc request chưa đúng?** | Điều chỉnh `requests`/`limits` từ 100m/128Mi lên 300m/256Mi | **Tài nguyên cho mỗi Pod/container** | Vertical Pod Autoscaler (VPA), resource tuning |
| **Node hiện có không đủ khả năng chứa Pod cần chạy?** | Thêm một hoặc nhiều VM/máy node | **Số lượng/cấu hình node** | Cluster Autoscaler, node provisioning, managed autoscaler |

Một sơ đồ quan hệ:

```mermaid
flowchart TB
    LOAD["Tải tăng / backlog / latency tăng"] --> DECIDE{"Nút thắt ở đâu?"}
    DECIDE -->|"Cần nhiều bản sao xử lý"| HPA["HPA: tăng Deployment replicas"]
    DECIDE -->|"Mỗi Pod cần nhiều CPU/RAM"| VPA["VPA/rightsizing: đổi per-container resources"]
    DECIDE -->|"Không đủ chỗ để schedule Pods"| NA["Node autoscaler: tăng node capacity"]
    HPA --> PODS["Pod mới được tạo"]
    VPA --> RES["Pod/container resource requests/limits thay đổi theo cơ chế hỗ trợ"]
    PODS --> SCHED{"Scheduler có thể đặt Pod?"}
    RES --> SCHED
    SCHED -->|"Có"| READY["Pod start + Ready + nhận tải"]
    SCHED -->|"Không do thiếu năng lực có thể bổ sung"| NA
    NA --> JOIN["Node mới join và Ready"]
    JOIN --> SCHED
```

**Không có chuyện một cơ chế luôn “cao cấp hơn” cơ chế khác.** Một cluster có thể có HPA mà không có VPA, hoặc node autoscaler mà không có HPA; cũng có thể dùng cả ba với cấu hình tránh tranh quyền.

### 1.1. Scale out/in — thay số replicas

```text
Deployment web:
  replicas=3
    Pod web-a 100m request CPU, 128Mi request memory
    Pod web-b 100m request CPU, 128Mi request memory
    Pod web-c 100m request CPU, 128Mi request memory

HPA scale out:
  replicas=6
    sáu Pod, mỗi Pod vẫn request 100m CPU, 128Mi memory
```

Tăng replicas không tự nhân CPU của **một** Pod. Tổng requests CPU của ứng dụng tăng từ 300m lên 600m, nhưng **số CPU thực sử dụng** và throughput còn phụ thuộc traffic distribution, application parallelism và node capacity.

### 1.2. Scale up/down — thay yêu cầu tài nguyên của Pod

```text
Trước:
  Pod web-a: CPU request 100m, memory request 128Mi

Sau rightsizing:
  Pod web-a: CPU request 300m, memory request 256Mi
```

Chuyện này thường làm Pod mới **khó schedule hơn** trên node nhỏ, dù số Pod giữ nguyên. VPA có thể đề xuất/áp dụng theo controller và cluster capabilities, hoặc nhóm vận hành điều chỉnh manifest thủ công.

**Không đánh đồng “tăng CPU request” với “đã cấp thêm CPU vật lý”**: request là reservation cho scheduling và ảnh hưởng chia sẻ CPU, còn CPU limit (nếu có) có thể hạn chế CPU tối đa. Pod nhận năng lực CPU thực còn phụ thuộc node available capacity và cgroup scheduling.

### 1.3. Scale cluster — thay node capacity

```text
Trước:
  2 workers, mỗi node allocatable ~2 vCPU

Sau:
  3 workers, mỗi node allocatable ~2 vCPU
```

Thêm node không tự làm Deployment tăng replicas và cũng không tự làm một Pod đã chạy đột ngột nhận thêm memory. Scheduler có **nhiều chỗ hơn** cho các Pods mới hoặc Pods cần reschedule.

### 1.4. Giảm quy mô cũng có ba trục

- **HPA scale in:** giảm replicas, có thể hủy những Pods không còn cần thiết.
- **VPA giảm requests:** Pod có thể được điều chỉnh/tái tạo với reservation nhỏ hơn; rủi ro nếu giảm quá thấp so với peak.
- **Node scale down:** node autoscaler cố gắng loại bỏ capacity thừa và di chuyển/evict Pods theo chính sách, bị hạn chế bởi PDB, scheduling constraints, local storage, quotas hoặc đặc tính provider.

Tất cả đều phải xem availability, in-flight requests, shutdown grace period, data durability và cost.

---

## 2. Ví dụ tổng hợp trước khi đi vào từng controller

Một hệ thống ban đầu:

```text
Cluster:
  node-a allocatable CPU = 2 cores
  node-b allocatable CPU = 2 cores

Deployment api:
  replicas = 3
  each Pod CPU request = 500m (0.5 core)
  each Pod memory request = 256Mi
```

Ba Pods cần tổng CPU requests khoảng:

\[
3 \times 0.5 = 1.5 \text{ core}
\]

Khi traffic tăng, HPA muốn 7 replicas:

\[
7 \times 0.5 = 3.5 \text{ cores}
\]

Về mặt tổng CPU requests, 4 cores allocatable của hai node có thể đủ **nếu** không có Pods khác chiếm requests và các constraints cho phép xếp chỗ. Nhưng không được suy rằng tất cả 7 Pods chắc chắn schedule chỉ từ phép cộng:

- CPU requests của kube-system, ingress, logging và những workload khác cũng sử dụng capacity.
- Memory, Pod slots, storage, GPU, topology constraints, taints/tolerations có thể chặn scheduling.
- Capacity bị chia **theo từng node**, không phải một “CPU pool toàn cluster” scheduler muốn đặt đâu cũng được.
- DaemonSets và kube/system reserved resources giảm khả năng phân bổ.
- HPA yêu cầu replicas mới trước khi node autoscaler có thể phản ứng với Pending/unschedulable Pods.

Nếu một số Pods mới Pending do `Insufficient cpu`, node autoscaler có thể thêm node **nếu có cấu hình và một node group/template khả thi**. Nhưng node mới cần thời gian provision, join, pull images rồi Pod mới Ready; throughput không tăng tức thì.

### 2.1. Bốn câu hỏi khi thấy CPU cao

1. CPU cao của **Pod** hay **node**? Metrics đang đo usage, request utilization hay quota/throttling?
2. Có thể xử lý nhiều requests bằng thêm replicas không? App có stateless/parallelizable không?
3. Có đủ node capacity cho những replicas mới không? Pods hiện tại có Pending không?
4. Nếu Pod vẫn thiếu memory hoặc thường OOM, có cần rightsizing per Pod thay vì tăng số bản sao?

Không trả lời tất cả bằng `kubectl scale deployment --replicas=20`.

---

## 3. Horizontal Pod Autoscaler (HPA) điều chỉnh số Pod thế nào?

HPA là controller chuẩn Kubernetes dùng **scale subresource** của resource mục tiêu, thường Deployment, StatefulSet hoặc resource hỗ trợ scaling phù hợp, để điều chỉnh desired replicas theo metrics.

Điển hình:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: api-hpa
  namespace: app
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: api
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
```

Khi HPA hoạt động, nó cập nhật `Deployment.spec.replicas` qua scale endpoint; Deployment/ReplicaSet controllers tạo hoặc xóa Pod để tiến tới số bản sao mong muốn.

**HPA không sửa `resources.requests/limits` của mỗi Pod.** Đó là điểm khác biệt chính với VPA.

### 3.1. Điều kiện để CPU HPA hoạt động

Cần tối thiểu:

- HPA controller chạy trong control plane.
- Metrics API/resources có dữ liệu phù hợp, thường qua **metrics-server** hoặc hệ thống cung cấp metrics.k8s.io.
- Containers trong Pods mục tiêu có **CPU requests** phù hợp để tính `% utilization` theo cách resource metric.
- Pods ở trạng thái/độ sẵn sàng cho phép HPA tính metric hợp lý.
- HPA `scaleTargetRef` trỏ đúng Deployment/scale target.
- `minReplicas <= maxReplicas` và quota/admission không chặn số Pod mong muốn.
- Môi trường scheduler/node có thể nhận các Pods mới (để scale out đem lại năng lực thực).

HPA cũng có thể dùng `AverageValue` CPU/memory hoặc custom/external metrics, nhưng các kiểu target có yêu cầu adapter/định nghĩa khác.

### 3.2. Metrics-server không phải bộ autoscaler

```text
kubelets/cAdvisor metrics
      ↓
metrics-server (tổng hợp/đưa ra resource metrics API)
      ↓
HPA controller đọc usage
      ↓
HPA cập nhật scale target desired replicas
      ↓
Deployment controller tạo Pods
      ↓
Scheduler/kubelet chạy Pods
```

`metrics-server` cung cấp **resource metrics** cho các tác vụ như HPA và `kubectl top`. Nó không tự tạo thêm Pods hoặc nodes.

Ngược lại, có Metrics API hoạt động không chứng minh HPA được cấu hình đúng hoặc workload đang scale.

### 3.3. Tăng số Pod không có nghĩa các Pod Ready ngay

Một HPA có thể báo:

```text
REPLICAS: 8 desired
Deployment: 4/8 available
New Pods: 4 Pending
```

Khi đó HPA đã làm đúng nhiệm vụ cập nhật desired replicas, nhưng ứng dụng chưa có 8 replicas hoạt động. Phải đọc Deployment/Pod status và scheduler Events để xem thiếu node capacity, image pull, readiness, quota hay resources.

---

## 4. Công thức cốt lõi của HPA

Với một metric thích hợp, một công thức khái niệm của HPA:

\[
\text{desiredReplicas} =
\left\lceil
\text{currentReplicas}
\times
\frac{\text{currentMetricValue}}{\text{desiredMetricValue}}
\right\rceil
\]

Đây là phép tính **định hướng**, trước khi áp các yếu tố như tolerance, stabilization, missing metrics, readiness delays, multiple metric rules và giới hạn min/max.

### 4.1. Ví dụ CPU utilization

Giả sử:

```text
Current replicas = 4
Average CPU utilization = 90% of requests
Target CPU utilization = 60%
```

Tính:

\[
\left\lceil 4 \times \frac{90}{60}\right\rceil
=
\left\lceil 6\right\rceil
=
6
\]

HPA có thể muốn tăng từ 4 lên 6 replicas, **nếu** không bị những rule khác hạn chế.

### 4.2. Vì sao sử dụng CPU request làm mẫu số?

Container:

```yaml
resources:
  requests:
    cpu: "200m"
  limits:
    cpu: "500m"
```

Nếu CPU usage trung bình quan sát được là `140m`, utilization theo request:

\[
\frac{140m}{200m} \times 100\% = 70\%
\]

**Không** lấy `140m / 500m = 28%` để diễn giải CPU HPA utilization target.

Đổi request từ `200m` lên `400m` trong khi CPU usage giữ `140m` làm utilization giảm từ 70% xuống 35%, có thể thay quyết định HPA **mà traffic không đổi**. Đây là điểm HPA và VPA dễ xung đột khi dùng cùng metric CPU.

### 4.3. Ví dụ scale-in

```text
Current replicas = 8
Average CPU = 25% requests
Target = 50%
```

Toán học:

\[
\left\lceil 8 \times \frac{25}{50} \right\rceil = 4
\]

Nhưng HPA thường có **scale-down stabilization** và chính sách giới hạn tốc độ scale theo cấu hình/default controller, nên **không nhất thiết giảm ngay từ 8 xuống 4** ở một lần đọc metric.

### 4.4. Ví dụ tolerance

Giả sử hiện tại 73% và target 70%:

\[
\frac{73}{70} \approx 1.043
\]

Chênh lệch tương đối nhỏ có thể nằm trong tolerance do HPA controller/cluster cấu hình, dẫn tới **không scale** dù công thức trần làm tròn cho số khác.

Vì vậy, không dự đoán số replicas **đúng từng giây** chỉ từ một dòng `kubectl top` hoặc snapshot metric.

### 4.5. HPA với nhiều metrics

HPA `autoscaling/v2` có thể khai báo nhiều metrics, ví dụ CPU utilization và custom requests-per-second. Controller tính yêu cầu số replicas theo từng metric rồi thường chọn **giá trị lớn nhất** phù hợp, với các quy tắc xử lý metric lỗi/scale-down riêng.

Điều này giúp bảo vệ trước nhiều nút thắt nhưng cũng dễ tăng replicas vì một metric nhiễu. Cần hiểu:

- Metric là per-Pod average hay object/external total?
- Unit/label dimensions có đúng không?
- Missing metrics được xử lý thế nào?
- Một metric lỗi có thể ảnh hưởng scale-down hay không?
- Load có chia đều lên mọi replica không?
- Scale-up có làm metrics giảm thực sự hay gây bottleneck phía dưới?

---

## 5. HPA scale khi nào phù hợp?

Horizontal scaling phù hợp nhất khi:

- Ứng dụng có thể chạy **nhiều replicas độc lập**.
- Traffic có thể phân phối qua Service/load balancer hoặc queue workers.
- State không bị giữ cố định trong memory riêng một Pod mà client bắt buộc phải quay lại.
- Có đủ memory/CPU per Pod để từng instance khỏe.
- Startup/readiness đủ nhanh so với tốc độ thay đổi tải.
- Metrics phản ánh **workload pressure**, không chỉ utilization vô nghĩa.

Ví dụ:

| Workload | HPA có hữu ích? | Điều cần cân nhắc |
| --- | --- | --- |
| Stateless HTTP API | Thường có | Readiness, DB pool, session, retries |
| Frontend web renderer | Thường có | Cache warmup, high CPU during startup |
| Message consumer | Có thể rất tốt | Backlog/lag metrics có thể phản ánh tải tốt hơn CPU |
| StatefulSet shard workers | Có thể, nếu app hỗ trợ | Replication membership, data placement, quorum |
| Single writer database | Thường không dùng HPA đơn giản | Data consistency, leadership, replication design |
| CPU-bound batch Job | Thường dùng Job parallelism/KEDA hoặc controller thích hợp | HPA không thay semantics completion của Job |
| GPU model inference | Có thể, nếu capacity cho phép | Model load time, GPU scheduling, request/latency metrics |

**Không biến một database thành horizontally scalable chỉ bằng thêm `replicas`.** Ứng dụng phải có kiến trúc scale-out phù hợp.

### 5.1. Readiness probes quyết định replica mới có nhận traffic

Một Pod mới có thể đã ở trạng thái Running nhưng ứng dụng chưa sẵn sàng:

```text
Pod Running, Ready=False
Service EndpointSlice: endpoint chưa Ready
```

HPA tính thêm Pod không đồng nghĩa requests đã được route tới nó. Cần startup/readiness probes đúng, cache warmup có kiểm soát, connections pool và graceful termination.

### 5.2. Scale-in phải bảo vệ in-flight requests

Khi giảm số Pod:

- Pod nhận termination signal và grace period.
- Endpoint/Service dataplane cần thời gian ngừng gửi traffic.
- Application nên xử lý SIGTERM và kết thúc requests đang chạy.
- Cần hạn chế việc đóng kết nối đột ngột, nhất là gRPC/WebSocket.
- PDB và disruption semantics không phải cơ chế bảo đảm mọi loại HPA-initiated Pod removal đều bị cản theo cách bạn mong đợi.

**Không xem `maxReplicas`/`minReplicas` như SLA availability** nếu app không có readiness, replication và graceful shutdown.

---

## 6. `autoscaling/v2`: một HPA mẫu có behavior rõ ràng

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: api-hpa
  namespace: app
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: api
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Pods
          value: 4
          periodSeconds: 60
        - type: Percent
          value: 100
          periodSeconds: 60
      selectPolicy: Max
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Pods
          value: 1
          periodSeconds: 60
```

Phân tích:

- `scaleTargetRef` chọn resource có scale subresource.
- `minReplicas: 2` là sàn khi HPA hoạt động; không phải PDB hay số Pod Ready đảm bảo.
- `maxReplicas: 10` là trần desired replicas; không bảo đảm cluster có capacity.
- `averageUtilization: 70` nghĩa là trung bình CPU usage so với CPU requests của các Pods được tính.
- `scaleUp` cho phép tăng nhanh theo lựa chọn policy, còn scaleDown có cửa sổ ổn định và giảm theo bước được cấu hình.
- `behavior` điều chỉnh tốc độ và ổn định, không thay CPU metric calculation.

### 6.1. `minReplicas` không đồng nghĩa có thể scale về 0

Trong HPA cổ điển, `minReplicas` thường đặt từ 1 trở lên; hỗ trợ scale-to-zero có những điều kiện/feature và metrics khác nhau tùy Kubernetes version. **Không mặc định HPA CPU resource metric có thể tự scale Deployment từ 0 lên 1** khi không có Pods để đo CPU.

Nếu workload cần scale from zero theo queue events, có thể xem **KEDA** hoặc implementation event-driven thích hợp khi cluster đã được cài, và cần hiểu cold start/SLO.

### 6.2. Vì sao không nên gắn một HPA vào nhiều targets?

Một HPA có một `scaleTargetRef` cụ thể; nó không phải bộ cân bằng quotas giữa nhiều Deployments. Nếu một API phụ thuộc DB hoặc queue workers, HPA của API không tự scale dependency tương ứng.

Muốn phối hợp nhiều workloads, dùng controller/metrics cho từng workload và có capacity planning, tránh scale application vượt quá giới hạn backend.

### 6.3. Không để nhiều hệ thống cùng tranh `.spec.replicas`

Khi HPA active, một pipeline liên tục apply Deployment YAML có:

```yaml
spec:
  replicas: 3
```

có thể tranh chấp với HPA muốn 8 replicas tùy cơ chế quản lý field và workflow GitOps. `kubectl scale --replicas=4` cũng có thể bị HPA ghi đè ở kỳ reconcile tiếp theo.

Trong GitOps/Helm, thống nhất **ai sở hữu scale subresource**; có thể tránh quản lý replicas tĩnh khi HPA hoạt động nếu tool/provider hỗ trợ.

---

## 7. Resource requests và limits là nền tảng của autoscaling

Một container mẫu:

```yaml
resources:
  requests:
    cpu: "200m"
    memory: "128Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
```

### 7.1. Requests là cam kết scheduling, không phải mức sử dụng bắt buộc

Scheduler xem các Pod requests so với Node allocatable, sau khi xét các yêu cầu scheduling khác. Một Pod request `500m` CPU có thể **đang dùng chỉ 30m**; scheduler vẫn cần dành capacity theo request để đảm bảo khả năng đặt Pod.

Nói cách khác:

```text
Node free actual CPU today ≠ Node unallocated requested CPU
```

Một node `kubectl top node` báo sử dụng CPU thấp vẫn có thể không schedule Pod mới nếu tổng **requests đã đặt** gần Node allocatable.

### 7.2. Limits kiểm soát runtime, với đặc điểm khác nhau

- **CPU limit** thường dẫn tới throttling khi process muốn dùng nhiều CPU hơn quota phù hợp. Nó không nhất thiết giết container chỉ vì muốn vượt CPU limit.
- **Memory limit** thường là ngưỡng cgroup; process có thể bị `OOMKilled` khi memory usage vượt và không thể thu hồi đủ, dù scheduler đã đặt Pod thành công.
- Giữ request quá thấp so với peak có thể làm HPA CPU utilization tăng sớm hoặc packing quá đông.
- Đặt request quá cao khiến Pods Pending và tăng chi phí node dù CPU thực sử dụng thấp.
- Đặt limit CPU quá chặt có thể làm latency tăng do throttling; HPA thêm replicas có thể giúp nếu traffic phân phối được, nhưng không sửa bottleneck của từng request CPU-bound khi đã bị limit.
- VPA rightsizing có thể giúp cân đối request/limit nhưng cần hiểu các policies và Pod restart/change mechanism.

### 7.3. Memory scaling khác CPU scaling

CPU utilization tương đối có tính hồi phục nhanh khi tải giảm. Memory working set, caches, memory leak và heap tuning **không có cùng đặc tính**:

```text
Memory usage tăng đều do leak
    ↓
HPA theo memory có thể tăng replicas
    ↓
Tổng memory dùng còn tăng nhanh hơn
    ↓
Nodes chịu áp lực, OOM/eviction không tự hết
```

Nếu vấn đề là memory leak hoặc data structure per-Pod quá lớn, phải sửa ứng dụng và có thể điều chỉnh heap/resources. **Thêm replicas không phải cách chữa memory leak**.

### 7.4. Công thức CPU utilization minh họa

| CPU request/Pod | CPU actual usage | Utilization theo request |
| --- | --- | --- |
| `100m` | `80m` | 80% |
| `200m` | `80m` | 40% |
| `400m` | `80m` | 20% |
| `250m` | `300m` | 120% |

Có thể usage vượt request vì request **không** phải CPU cap; usage chịu limits và năng lực node. HPA `averageUtilization` có thể trên 100%.

### 7.5. QoS và requests/limits

Kubernetes QoS classes (Guaranteed, Burstable, BestEffort) ảnh hưởng hành vi eviction và resource protection. Nhưng:

- QoS không trực tiếp nói HPA có cần scale hay không.
- HPA CPU utilization yêu cầu request phù hợp.
- Scheduler dựa trên requests, không dựa trên QoS label một cách đơn giản.
- VPA recommendations có thể thay QoS khi requests/limits được điều chỉnh theo policy.

Không đổi tất cả containers sang `Guaranteed` chỉ để cho HPA chạy.

---

## 8. Vertical Pod Autoscaler (VPA) làm gì?

**VPA** là một addon/controller trong hệ sinh thái Kubernetes, không phải một core controller được bảo đảm cài trên mọi cluster. Nó phân tích sử dụng tài nguyên của workloads để **đề xuất** hoặc **điều chỉnh CPU/memory requests** (và có thể limits theo policy), nhằm tránh cấp quá thiếu hoặc quá dư.

Khác HPA:

```text
HPA: 3 Pods → 6 Pods, resources per Pod giữ nguyên
VPA: 3 Pods vẫn là 3 về ý định scale,
     requests/limits của containers thay đổi theo đề xuất/policy
```

VPA có thể cấu thành các thành phần như recommender, updater và admission controller, tùy cách cài.

### 8.1. Ba nhóm chức năng của VPA

| Thành phần | Nhiệm vụ |
| --- | --- |
| **Recommender** | Tính toán recommendations từ lịch sử usage, limits/constraints và signals |
| **Updater** | Quyết định khi nào cập nhật resource của Pods, có thể yêu cầu thay Pods theo update mode/version |
| **Admission controller** | Áp recommended resources khi Pods mới được tạo qua API admission, theo cấu hình |

Resource type thường là:

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
```

**Không apply nếu cluster chưa cài CRDs và controller VPA**, và không nhầm VPA với autoscaling/v2 HPA API.

### 8.2. VPA recommendation khác actual adjustment

Một VPA có thể hiển thị:

```text
lowerBound:    CPU 100m, memory 128Mi
target:        CPU 250m, memory 384Mi
upperBound:    CPU 600m, memory 768Mi
```

Các số chỉ là ví dụ. Recommendation không có nghĩa Pod hiện tại đã được đổi request/limit. Phải kiểm tra **Pod spec live**, controller conditions/events và update mode.

### 8.3. Update modes và khả năng in-place resize

VPA thường có những mode với semantics như:

- `Off`: theo dõi/đề xuất mà không áp resources tự động.
- `Initial`: áp recommendation khi Pod mới tạo, không chủ động cập nhật Pod đang chạy theo cách buộc restart.
- `Recreate` hoặc cơ chế thay Pod: thay/restart Pod theo policy để nhận resources mới.
- `Auto`: behavior tùy phiên bản VPA và Kubernetes, có thể ưu tiên in-place resize nếu implementation và cluster hỗ trợ, hoặc phải recreate Pod.

Với Kubernetes có tính năng **in-place Pod resize** phù hợp, một số resource changes có thể được thực hiện không cần Pod recreation. Nhưng **không được mặc định** mọi VPA release, container policy, OS/driver và resource type đều được in-place resize. Kiểm tra feature support, `resizePolicy`, Pod conditions, policy admission và VPA release docs.

### 8.4. Rủi ro VPA liên tục thay Pods

Nếu load thay đổi thất thường và VPA cứ thay Pod:

- Mỗi recreation có cold start, cache loss và readiness window.
- Stateful workloads có thể phải di chuyển data.
- PDB có thể hạn chế voluntary disruption.
- Có thể tăng latency/503 khi capacity chưa đủ.
- Các Pod requests mới lớn có thể không schedule được nếu node nhỏ.

VPA phù hợp với rightsizing có quan sát, policies và change windows, không phải công tắc “tự tăng CPU không tác động gì”.

### 8.5. Khi nào VPA hữu ích?

- CPU/memory usage ổn định hoặc có quy luật, nhưng requests hiện tại quá cao/thấp.
- Ứng dụng khó scale ngang hoặc per-Pod heap/caches cần tăng.
- Recommender dùng để khám phá size tối ưu trước khi đặt requests thủ công.
- CronJobs/Jobs hoặc các Pods tạo mới thường xuyên có thể hưởng lợi từ recommendations lúc khởi tạo nếu controller hỗ trợ.
- Workload có memory OOM vì request/limit size không đủ, sau khi đã loại trừ memory leak.

**VPA không sửa ứng dụng bị leak hoặc IO bottleneck**, không tự tạo node mới, không tự nâng storage throughput hay database quota.

---

## 9. VPA policy và mẫu manifest chỉ để tham khảo

> **Chỉ dùng khi cluster đã cài VPA và chính sách cho phép.** Ví dụ này không tự tạo CRD/controller.

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: api-vpa
  namespace: app
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: api
  updatePolicy:
    updateMode: "Off"
  resourcePolicy:
    containerPolicies:
      - containerName: "*"
        controlledResources:
          - cpu
          - memory
        minAllowed:
          cpu: "100m"
          memory: "128Mi"
        maxAllowed:
          cpu: "2"
          memory: "2Gi"
```

Giải thích:

- `targetRef` chọn workload mục tiêu.
- `updateMode: "Off"` dùng VPA để xem recommendations mà không tự tạo resource changes. Phù hợp cho bước khảo sát an toàn.
- `containerPolicies[].containerName: "*"` áp chính sách cho containers phù hợp theo implementation.
- `controlledResources` chỉ định CPU/memory; không phải mọi resource đều được VPA hỗ trợ.
- `minAllowed`/`maxAllowed` là guardrails cho recommendation; không phải node capacity guarantee.
- VPA có thể tính target vượt ngân sách nếu policies không phù hợp, hoặc không thể tạo Pod vì quota/admission.

**Đừng chọn `"Auto"` cho production khi chưa hiểu implementation**. Trong lab nhỏ, có thể bắt đầu `Off`, quan sát recommendations, sau đó deliberate rollout có duyệt.

### 9.1. Những metrics VPA cần

VPA recommender thường sử dụng lịch sử resource usage và thuật toán đề xuất riêng, có thể kèm checkpoint/histogram. Khác với HPA phản ứng nhanh theo target hiện tại, rightsizing của VPA có thể cần dữ liệu đủ dài và xem peak/trends.

Nếu chỉ tạo VPA 30 giây rồi thấy recommendation chưa xuất hiện, không kết luận VPA lỗi ngay. Kiểm tra metrics, thời gian quan sát, cluster addon health và release docs.

### 9.2. VPA điều chỉnh requests không đồng nghĩa limits đúng

Tùy `controlledValues`, policy và Pod resource ratio, VPA có thể tác động tới requests hoặc requests+limits theo behavior được hỗ trợ.

Một container có:

```yaml
requests:
  memory: 256Mi
limits:
  memory: 256Mi
```

nếu VPA tăng memory request lên 512Mi mà limit vẫn 256Mi thì cấu hình bất hợp lý hoặc không hợp lệ; controller/admission cần xử lý theo policy. Do đó thiết kế `controlledValues`, min/max và memory limits phải đồng bộ, không chỉ xem target request đơn lẻ.

---

## 10. HPA và VPA có thể tranh nhau vì cùng CPU metric

Giả sử:

```text
Deployment replicas=4
Each Pod CPU usage = 150m
Each Pod CPU request = 200m
HPA target CPU utilization = 75%
```

Utilization:

\[
150m / 200m = 75\%
\]

HPA có thể xem đó là đúng target.

VPA đề nghị nâng request lên `400m`, còn CPU usage chưa thay:

\[
150m / 400m = 37.5\%
\]

HPA có thể giảm replicas vì target utilization thấp hơn. Sau đó mỗi Pod có thể nhận nhiều traffic hơn, usage lại tăng, và hai controller **làm hệ thống dao động** nếu không có guardrails/thống nhất.

### 10.1. Quy tắc phối hợp thực dụng

- **Tránh để HPA CPU-utilization và VPA cùng tự điều khiển CPU requests của cùng workload** mà không có một chiến lược rõ ràng.
- Một phương án: HPA theo **external/custom metrics** như QPS/lag/latency hoặc metrics không trực tiếp bị VPA thay mẫu số, còn VPA rightsizing CPU/memory với constraints phù hợp.
- Một phương án: dùng VPA `Off` để thu recommendations, thay requests theo PR/change window, HPA tiếp tục hoạt động sau khi test lại.
- Một phương án: tách domains, ví dụ HPA theo CPU còn VPA chỉ điều chỉnh **memory** với policy phù hợp, nhưng phải xem memory/performance tác động gián tiếp.
- Một số implementations phối hợp autoscalers có cơ chế chuyên biệt, nhưng không giả định mọi cluster đều có.

### 10.2. Tranh quyền trên `Deployment.spec.replicas` khác tranh CPU request

HPA thay **scale subresource/replica count**.

VPA thay **per-container resources** thông qua admission/updater/in-place mechanisms phù hợp.

Chúng không nhất thiết sửa cùng field, nhưng có thể gây **feedback loop trên metric** và cùng kích hoạt scheduling, cold start hoặc cost. Điều hành autoscaling đòi hỏi hiểu chuỗi tác động, không chỉ kiểm conflict của YAML fields.

---

## 11. Node autoscaler giải quyết nút thắt nào?

Node/cluster autoscaling bổ sung hoặc loại bỏ **compute capacity của cluster** bằng thay số/cấu hình nodes. Có nhiều implementation:

- **Cluster Autoscaler (CA):** phân tích các Pods unschedulable, node groups và khả năng bổ sung node; cũng cân nhắc scale-down khi node không còn cần thiết.
- **Karpenter:** hệ thống node provisioning theo yêu cầu Pod, có cách chọn capacity/instance types và consolidation riêng khi được cài.
- **Managed node auto-provisioning / cloud autoscaling:** provider có thể tích hợp các cơ chế khác với kubeadm cluster tự quản.

Không đồng nhất tất cả thành một controller luôn có tên `cluster-autoscaler` hoặc ở `kube-system`.

### 11.1. Điểm kích hoạt quan trọng: Pod không schedule được

Luồng phổ biến:

```text
HPA / Deployment / Job tạo Pod mới
  ↓
Scheduler không tìm được node phù hợp
  ↓
Pod Pending với FailedScheduling:
  0/N nodes available: Insufficient cpu ...
  ↓
Node autoscaler xem có node group/template nào giúp được
  ↓
Yêu cầu cloud/provider tạo node
  ↓
Node join, Ready, networking/DaemonSets hoạt động
  ↓
Scheduler thử lại, Pod được đặt và start
```

**Không phải:** CPU `kubectl top nodes` > 80% thì Cluster Autoscaler mặc định phải tăng node.

Nếu mọi Pod đã schedule, dù CPU thực dùng rất cao, CA theo unschedulable pressure có thể không có lý do scale-out. HPA hoặc controller nào đó phải yêu cầu **thêm Pods** hoặc resources requests/new workload làm scheduler thiếu capacity.

### 11.2. `Pending` không có nghĩa auto-scale node chắc chắn xảy ra

Một Pod Pending có thể do:

- `Insufficient cpu`/`memory`/`ephemeral-storage` trong những node types có thể thêm.
- Node selector/affinity không match bất kỳ node group nào.
- Taint mà Pod không có toleration.
- Zone/topology/PV node affinity không khả thi.
- Quota/limit range/admission ngăn Pod được tạo từ trước.
- GPU/extended resource không được nodepool hỗ trợ.
- Nodepool đã đạt max size, cloud quota hết, provisioning API gặp lỗi.
- Pod request lớn hơn mọi instance type được phép.
- Pod không schedule vì nguyên nhân không thể khắc phục bằng thêm node.

**Node autoscaler chỉ có thể tăng capacity hữu ích nếu nó có một loại node phù hợp để bổ sung và còn quyền/quota.**

### 11.3. Scheduler xét capacity theo request, không phải CPU usage tức thời

Ví dụ:

```text
node-a allocatable CPU 2000m
already scheduled Pods requested CPU 1900m
actual CPU usage of those Pods: 400m

new Pod CPU request: 500m
```

CPU thực tế mới 400m, nhưng phần chưa được đặt theo requests chỉ còn khoảng 100m, nên new Pod có thể `Pending: Insufficient cpu`.

Node autoscaler có thể thêm node để chứa new Pod dù `kubectl top node` báo CPU thấp. Đây là **hành vi đúng** theo scheduler resource accounting.

### 11.4. Thêm node không tự chuyển mọi Pod cũ sang node mới

Scheduler chủ yếu đặt **unscheduled Pods**; khi node mới xuất hiện, Pods đã chạy ở node cũ không tự động dàn đều trên nodes mới.

Muốn rebalance, cần deployment rollouts, descheduler hoặc controller/maintenance quy trình được phê duyệt, và phải xét PDB/state/local storage. Không kill Pods tùy tiện để “phân bố đẹp”.

### 11.5. Scale-down nodes phức tạp vì disruption

Muốn xóa một node an toàn, autoscaler cần xem:

- Pods có thể được reschedule ở đâu.
- PodDisruptionBudget và voluntary disruptions.
- DaemonSets/static mirror Pods, system critical Pods.
- Local ephemeral data và đặc tính eviction.
- Affinity, topology spread, taints và tolerations.
- PVC/zone/volume attachment.
- Graceful termination, drain và khả năng reload/availability.
- Provider instance termination/consolidation policies.

Một node dùng CPU rất ít **không nhất thiết có thể bị xóa** nếu Pod duy nhất trên đó không thể được di chuyển theo constraints.

---

## 12. Cơ chế phối hợp HPA → scheduler → node autoscaler

Một ví dụ thực tế:

```mermaid
sequenceDiagram
    participant C as Client load
    participant M as Metrics API
    participant H as HPA
    participant D as Deployment/ReplicaSet
    participant S as Scheduler
    participant N as Node autoscaler
    participant K as New node/kubelet
    C->>M: Tải làm CPU usage tăng
    M-->>H: Resource metrics
    H->>D: Desired replicas 3 → 6
    D->>S: Tạo 3 Pods mới
    S-->>D: 1 Pod có node, 2 Pods Pending
    S->>N: Unschedulable Pods được quan sát
    N->>K: Provision compatible node capacity
    K-->>S: Node Ready + allocatable
    S->>K: Bind remaining Pods
    K-->>D: Pods Running + Ready
    D-->>C: Nhiều backends phục vụ tải
```

Những điều cần nhớ:

1. **HPA quyết định số Pod**, không cung cấp VM/node.
2. **Deployment/ReplicaSet tạo Pods**, không quyết định cloud instance.
3. **Scheduler** tìm node đáp ứng requests và constraints.
4. **Node autoscaler** chỉ bổ sung node khi có nhu cầu unschedulable phù hợp với khả năng provisioning.
5. **Kubelet/CNI/Container runtime** cần hoàn thành startup; node Ready không đồng nghĩa Pod Ready.
6. Service/load balancer và readiness mới đưa traffic tới replicas khỏe.

### 12.1. Thời gian của ba vòng điều khiển khác nhau

| Cơ chế | Độ trễ thường chịu ảnh hưởng |
| --- | --- |
| HPA | Metric scrape/window, HPA sync, stabilization, controller rate |
| Deployment | ReplicaSet reconcile, image pulls, startup/readiness |
| Scheduler | Availability/constraints và scheduling retries |
| Node autoscaler | Detect Pending, cloud API provisioning, node bootstrap, DaemonSet/CNI startup |
| VPA | History/recommender, update mode, admission, eviction/resize |
| Application | Cache warmup, JVM startup, DB pool, load distribution |

Vì vậy, **không thiết kế autoscaling cho sudden traffic spikes chỉ dựa vào khả năng tạo node trong vài giây**. Dùng minimum replicas/headroom, request queueing, rate limits, pre-scaling hoặc reserved capacity khi latency SLO đòi hỏi.

### 12.2. HPA tăng nhưng node autoscaler không scale: có thể vì đâu?

- HPA tăng replicas, nhưng tất cả Pods mới vẫn schedule được; không cần node mới.
- Pods Pending vì PVC/affinity/taint/quota không được giải bằng thêm node.
- Autoscaler bị tắt, chưa cài, không có quyền cloud API.
- Node group ở max size hoặc cloud quota/capacity hạn chế.
- Pod request quá lớn/không phù hợp node types.
- Autoscaler có expander/backoff/provisioning constraints.
- `Pending` xuất phát từ Pod startup/CNI/ImagePull chứ không phải scheduler.

Không chẩn đoán CA chỉ từ `kubectl get hpa` — phải đọc **Pod events + autoscaler nodepool state/logs**.

---

## 13. Ba hình thức mở rộng nhìn qua ma trận quyết định

| Tiêu chí | Tăng Pod (HPA) | Tăng CPU/RAM Pod (VPA/rightsizing) | Tăng node (CA/Karpenter/provider) |
| --- | --- | --- | --- |
| Cấp thay đổi | Workload replicas | Container resource spec | Cluster infrastructure |
| Đối tượng thường cập nhật | Scale target `.spec.replicas` | `resources.requests/limits` | Nodepool/provisioned instances |
| Tín hiệu phổ biến | CPU/memory, custom/external metrics | Usage history/recommendations | Unschedulable scheduling demand |
| Có tăng throughput nếu app parallelizable? | Thường có | Có thể nếu một Pod thiếu resources | Gián tiếp sau khi Pods được bố trí |
| Có tăng số Pods không? | **Có** | Không phải chức năng chính | **Không tự động** |
| Có tăng total cluster CPU? | Không | Không | **Có** nếu thêm nodes |
| Có yêu cầu metrics-server? | Resource HPA thường có | Tùy addon/recommender/metrics pipeline | Không nhất thiết dựa vào metrics-server |
| Pod restart/cold start? | Pod mới start; old Pod scale-in terminate | Có thể recreate hoặc in-place theo support | Node mới start; Pods mới start |
| Phù hợp | Stateless/high concurrency | Sizing CPU/RAM per Pod | Pending Pods vì capacity |
| Chi phí | Nhiều Pod requests → có thể cần nodes | Mỗi Pod lớn hơn → ít density | Nhiều VMs/instances |
| Failure modes | Thêm replicas nhưng Pod Pending/NotReady | Resize không hiệu quả, Pod evictions | Cloud quota/taint/PDB/zone |
| Guardrails | min/max replicas, behavior, SLO | min/maxAllowed, update mode, PDB | nodepool min/max, constraints, consolidation |
| Ai thường sở hữu? | App/platform | App/platform capacity | Platform/cloud infrastructure |

### 13.1. Có nên dùng cả ba?

Có thể, nhưng cần một chiến lược:

```text
HPA: quyết định concurrency/replicas từ metric chính của ứng dụng
VPA Off: đưa recommendations để review và điều chỉnh resources định kỳ
Node autoscaler: cấp đủ capacity cho Pods khi scheduler thiếu node
```

Đây là pattern dễ kiểm soát hơn việc để HPA CPU utilization và VPA Auto cùng thay CPU request của một workload mà không có cơ chế phối hợp.

### 13.2. Một Pod không thể sửa bằng thêm nhiều Pod nếu request đơn quá lớn

Giả sử:

```text
Node types hỗ trợ tối đa 4Gi memory allocatable cho một Pod
Workload yêu cầu 8Gi memory request trên một Pod
```

Dù HPA tăng số Pod hay node autoscaler thêm node type 4Gi, Pod đó vẫn không schedule. Phải chọn node instance size phù hợp hoặc thay kiến trúc/workload resource request.

---

## 14. Quan sát autoscaling đúng bằng Kubernetes API

Trước khi làm lab, biết các lệnh quan sát:

```bash
kubectl get hpa -A
kubectl get deployments -A
kubectl get pods -A -o wide
kubectl get nodes -o wide
```

Với metrics:

```bash
kubectl top nodes
kubectl top pods -A
```

Với một HPA:

```bash
kubectl -n NAMESPACE describe hpa HPA_NAME
kubectl -n NAMESPACE get hpa HPA_NAME -o yaml
```

Với Deployment:

```bash
kubectl -n NAMESPACE get deployment DEPLOYMENT_NAME
kubectl -n NAMESPACE describe deployment DEPLOYMENT_NAME
kubectl -n NAMESPACE get pods -l app=YOUR_APP -o wide
```

Với scheduling:

```bash
kubectl -n NAMESPACE get events --sort-by=.lastTimestamp
kubectl -n NAMESPACE describe pod PENDING_POD_NAME
```

**Lưu ý:** `kubectl top` chỉ hoạt động nếu metrics API/resource metrics provider hoạt động và RBAC cho phép. Nếu metrics chưa có, đây là vấn đề cần chuẩn bị chứ không phải lý do tự cài metrics-server lên production.

### 14.1. HPA status không thay Deployment status

Một HPA có:

```text
DESIRED: 6
```

và Deployment:

```text
READY: 3/6
```

là hai tín hiệu khác nhau:

- HPA muốn 6 Pods.
- Chỉ 3 Pods Ready.
- 3 Pod khác có thể Pending, image pulling, starting hoặc failing readiness.

Để tính **năng lực phục vụ thật**, xem endpoints, readiness, latency, throughput và error rate.

### 14.2. Pod `Pending` cần đọc reason

```bash
kubectl -n NAMESPACE describe pod POD_NAME
```

Kết quả minh họa:

```text
Warning  FailedScheduling  ...  0/3 nodes are available: Insufficient cpu.
```

Khi đó node autoscaler có thể liên quan. Nhưng nếu Pod bị `ImagePullBackOff` hoặc container `CrashLoopBackOff`, thêm node thường **không sửa nguyên nhân**.

### 14.3. Khi nào HPA bị `unknown`?

```text
NAME      REFERENCE          TARGETS        MINPODS   MAXPODS   REPLICAS
api-hpa   Deployment/api     <unknown>/70%  2         10        3
```

`<unknown>` có thể do thiếu metrics-server, requests CPU thiếu, Pods chưa Ready, adapter lỗi hoặc permission/timing. HPA Events và conditions cung cấp nguyên nhân cụ thể; không suy HPA thiếu node nếu target metric còn chưa lấy được.

## 15. Chuẩn bị lab HPA an toàn và không thay cluster infrastructure

> **Phạm vi:** Namespace riêng `autoscaling-lab`, một Deployment mẫu, một ClusterIP Service, một HPA tối đa 5 replicas và một Job phát tải **có thời hạn**. Lab không cần cài VPA, không sửa nodepool, không cấu hình node autoscaler và không chạy trên production. Nếu cluster không có resource metrics, dừng ở bước quan sát; không tự cài addon vào cluster dùng chung.

### 15.1. Yêu cầu môi trường

- Có Kubernetes cluster thử nghiệm với ít nhất một worker phù hợp.
- `kubectl` truy cập được cluster và namespace được cấp quyền.
- Có quyền tạo Namespace, Deployment, Service, HPA, Job và xem Pods/Events trong namespace lab.
- Cluster hỗ trợ `autoscaling/v2` HPA.
- Resource metrics API hoạt động, thường do metrics-server.
- Có thể kéo image minh họa `registry.k8s.io/hpa-example` và `busybox:1.36`, hoặc có image tương đương được tổ chức chấp thuận.
- Node có headroom hợp lý, hoặc platform team cho phép thí nghiệm Pod Pending; **không cố kích hoạt cloud auto-provisioning ngoài ngân sách**.
- Tải do một Job ngắn hạn phát ra, không dùng Internet/public endpoint hoặc production database.

Image `registry.k8s.io/hpa-example` là mẫu CPU-serving HTTP dùng phổ biến trong hướng dẫn HPA; phiên bản, registry và chính sách image của cluster có thể yêu cầu một image thay thế tương đương. **Không xem việc tạo một HPA là bảo đảm replicas sẽ đổi**, vì metrics và traffic thực khác nhau.

### 15.2. Kiểm tra context và RBAC

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl version --client

kubectl auth can-i create namespaces
kubectl auth can-i create deployments.apps -n autoscaling-lab
kubectl auth can-i create services -n autoscaling-lab
kubectl auth can-i create horizontalpodautoscalers.autoscaling -n autoscaling-lab
kubectl auth can-i create jobs.batch -n autoscaling-lab
kubectl auth can-i get pods -n autoscaling-lab
kubectl auth can-i get events -n autoscaling-lab
```

Các `can-i` chỉ kiểm RBAC; cluster vẫn có admission/ResourceQuota/Pod Security/registry policies. Nếu context không phải lab hoặc không rõ chi phí cloud node autoscaling, **không áp manifests**.

### 15.3. Kiểm tra resource metrics

```bash
kubectl top nodes
kubectl top pods -A
```

Nếu `kubectl top` không hoạt động:

```bash
kubectl get --raw /apis/metrics.k8s.io/v1beta1/nodes
```

Một lỗi `NotFound` hoặc `ServiceUnavailable` có thể chỉ ra Metrics API chưa được đăng ký hoặc provider lỗi. Lệnh raw có thể bị RBAC chặn. Hãy nhờ platform team kiểm tra metrics-server/adapter và kubelet connectivity; **không** cài metrics-server tuỳ tiện bằng một YAML tải trên Internet.

### 15.4. Kiểm tra API HPA

```bash
kubectl api-versions | grep '^autoscaling/v2$'

kubectl api-resources | grep -i horizontalpodautoscaler
```

Khi cluster hỗ trợ, dùng `apiVersion: autoscaling/v2`; không dùng các manifests lỗi thời chỉ vì sao chép từ tutorial cũ.

### 15.5. Tạo namespace lab có sở hữu rõ

```bash
kubectl create namespace autoscaling-lab
kubectl get namespace autoscaling-lab
```

Nếu namespace đã có và bạn không chắc ai sở hữu, không áp/xóa bài vào đó; chọn tên namespace lab mới được phép và thay nhất quán trong YAML.

---

## 16. Manifest Deployment/Service có requests và readiness

File `hpa-demo-workload.yaml` gồm Deployment và Service:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: hpa-demo
  namespace: autoscaling-lab
  labels:
    app: hpa-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: hpa-demo
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: hpa-demo
    spec:
      containers:
        - name: web
          image: registry.k8s.io/hpa-example
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: "200m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          startupProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            failureThreshold: 12
---
apiVersion: v1
kind: Service
metadata:
  name: hpa-demo-svc
  namespace: autoscaling-lab
spec:
  type: ClusterIP
  selector:
    app: hpa-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

### 16.1. Vì sao cần CPU request?

Nếu container không có CPU request, **CPU utilization tính theo phần trăm requests của HPA có thể không xác định**, dẫn đến `unknown` và các Events/conditions về failed metrics.

Request:

```yaml
requests:
  cpu: "200m"
```

cùng target 50% nghĩa là HPA muốn usage trung bình khoảng:

\[
200m \times 50\% = 100m \text{ CPU mỗi Pod}
\]

đối với các Pods hợp lệ trong kỳ đo, chứ không phải 50% của CPU limit `500m`.

### 16.2. Vì sao có memory request/limit?

Scheduler cần xem memory capacity. Container HTTP PHP/Apache có memory overhead, image thật và workload quyết định usage. Những con số 128Mi/256Mi là **giả định lab**, không có nghĩa đã được benchmark cho production.

Nếu Pods OOMKilled, điều chỉnh requests/limits dựa trên metrics và logs, không cố làm HPA tăng Pod trước khi sửa per-Pod memory issue.

### 16.3. Vì sao `maxSurge`/`maxUnavailable` liên quan?

Deployment rolling update có thể tạm tạo thêm Pod khi thay image/config. `maxSurge: 1` và `maxUnavailable: 0` mô tả chiến lược rollout khi capacity cho phép. HPA tăng replicas cũng làm tổng requests tăng.

**Không mặc định `maxSurge: 1` bảo đảm không gián đoạn**: Pod có thể chưa Ready, rollout có thể chờ vì node thiếu resources, admission/PDB/health dependencies. Deployment rollout rules khác với node autoscaler scale-down disruptions.

### 16.4. Dry-run và apply

```bash
kubectl apply --dry-run=client -f hpa-demo-workload.yaml
kubectl apply --dry-run=server -f hpa-demo-workload.yaml

kubectl apply -f hpa-demo-workload.yaml
```

Chờ backend sẵn sàng:

```bash
kubectl -n autoscaling-lab rollout status deployment/hpa-demo \
  --timeout=180s

kubectl -n autoscaling-lab get deployments,pods,services -o wide

kubectl -n autoscaling-lab get endpointslices \
  -l kubernetes.io/service-name=hpa-demo-svc -o wide
```

Nếu readiness không đạt, đọc `describe pod`, logs và Events trước khi thử HPA.

### 16.5. Kiểm tra requests đã có trong Pod live

```bash
kubectl -n autoscaling-lab get deployment hpa-demo \
  -o jsonpath='{.spec.template.spec.containers[0].resources}{"\n"}'

kubectl -n autoscaling-lab get pods -l app=hpa-demo -o wide
```

Lưu ý Pod mutating admission có thể thay resource fields; dữ liệu trong Pod live/Deployment template sau API admission mới là thứ scheduler và controller sử dụng.

---

## 17. Tạo HPA cho Deployment mẫu

File `hpa-demo-autoscaler.yaml`:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: hpa-demo
  namespace: autoscaling-lab
  labels:
    app: hpa-demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: hpa-demo
  minReplicas: 1
  maxReplicas: 5
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 180
      policies:
        - type: Pods
          value: 1
          periodSeconds: 60
```

### 17.1. Tại sao chọn tối đa 5 Pods?

Chúng ta muốn có giới hạn dễ dự báo về CPU requests trong lab:

```text
MinReplicas 1:
  tổng CPU requests app ~200m

MaxReplicas 5:
  tổng CPU requests app ~1000m = 1 core
```

Chưa tính load generator, kube-system, metrics-server, memory, Pod overhead, DaemonSets và các workloads khác. **Không áp nếu cluster không có capacity/budget phù hợp.**

### 17.2. HPA không tác động memory per Pod

Dù scale tới 5 Pods, template vẫn đặt:

```yaml
requests:
  memory: "128Mi"
limits:
  memory: "256Mi"
```

Nếu một request đơn cần 400Mi memory, thêm replicas không sửa được lỗi `OOMKilled` ở Pod phục vụ request đó. Cần đổi architecture hoặc per-Pod memory/resources.

### 17.3. Apply

```bash
kubectl apply --dry-run=server -f hpa-demo-autoscaler.yaml
kubectl apply -f hpa-demo-autoscaler.yaml

kubectl -n autoscaling-lab get hpa hpa-demo -o wide

kubectl -n autoscaling-lab describe hpa hpa-demo
```

Một số thời điểm đầu HPA có `TARGETS <unknown>/50%`: metrics chưa có hoặc Pods chưa đủ sẵn sàng. Chờ dữ liệu, kiểm Events/conditions và resource requests trước khi kết luận lỗi.

### 17.4. Xem status conditions

```bash
kubectl -n autoscaling-lab get hpa hpa-demo -o yaml
```

Tìm:

- `status.currentReplicas` và `desiredReplicas`.
- `status.currentMetrics`.
- `AbleToScale`, `ScalingActive`, `ScalingLimited` conditions.
- Events về metric retrieval, desired changes và rate limits.
- HPA đã nhận đúng target Deployment chưa.

Một condition `ScalingLimited=True` có thể chỉ ra đã chạm `minReplicas`, `maxReplicas` hoặc giới hạn scaling behavior, không có nghĩa cluster đã hết CPU.

---

## 18. Phát tải ngắn hạn bằng Job có giới hạn

> **Chỉ chạy trong môi trường lab.** Job dưới đây phát HTTP requests vào Service **nội bộ namespace** trong tối đa khoảng 120 giây, chỉ một Pod, resources nhỏ, không thử trên production. HPA có thể không tăng nếu app CPU usage không vượt target lâu đủ hoặc node/kubelet metrics chưa cập nhật.

### 18.1. File `hpa-load-job.yaml`

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: hpa-load
  namespace: autoscaling-lab
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 0
  activeDeadlineSeconds: 120
  ttlSecondsAfterFinished: 600
  template:
    metadata:
      labels:
        app: hpa-load
    spec:
      restartPolicy: Never
      containers:
        - name: load
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              set -eu
              deadline=$(( $(date +%s) + 90 ))
              count=0
              while [ "$(date +%s)" -lt "$deadline" ]; do
                wget -qO- http://hpa-demo-svc:80/ >/dev/null 2>&1 || true
                count=$((count + 1))
              done
              printf 'requests attempted: %s\n' "$count"
          resources:
            requests:
              cpu: "25m"
              memory: "16Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

**Giới hạn có chủ đích:**

- `parallelism: 1`: chỉ một Job Pod.
- `activeDeadlineSeconds: 120`: Job không chạy vô hạn nếu gặp lỗi/hung process.
- Loop trong container kết thúc sau khoảng 90 giây.
- CPU/memory requests/limits của load generator không quá lớn.
- `ttlSecondsAfterFinished` có thể dọn Job tự động khi controller hỗ trợ.
- HTTP chỉ tới ClusterIP Service lab, không tới Internet.

Lệnh `wget` có `|| true` để job tiếp tục dù một request thất bại; vì vậy **Job Completed không đồng nghĩa mọi request thành công**. Dùng logs, HPA metrics và HTTP test độc lập để diễn giải kết quả.

### 18.2. Apply và quan sát

```bash
kubectl apply --dry-run=server -f hpa-load-job.yaml
kubectl apply -f hpa-load-job.yaml
```

Trong terminal khác:

```bash
kubectl -n autoscaling-lab get hpa hpa-demo -w
```

Nhấn `Ctrl+C` để dừng watch khi đã quan sát đủ.

Quan sát replicas/Pods:

```bash
kubectl -n autoscaling-lab get deployment hpa-demo

kubectl -n autoscaling-lab get pods -l app=hpa-demo -o wide

kubectl -n autoscaling-lab top pods -l app=hpa-demo

kubectl -n autoscaling-lab describe hpa hpa-demo
```

### 18.3. Dữ liệu minh họa không phải cam kết

Một kết quả **giả định**:

```text
NAME       REFERENCE             TARGETS    MINPODS   MAXPODS   REPLICAS
hpa-demo   Deployment/hpa-demo   120%/50%  1         5         3
```

Diễn giải:

- Metric CPU trung bình đang 120% requests trong kỳ mà controller quan sát.
- Target 50%; HPA có xu hướng scale out nhưng bị `maxReplicas`, `behavior` và metric sampling chi phối.
- `REPLICAS` là hiện trạng HPA/status tại thời điểm xem, không chứng minh 3 Pods đều Ready.

Phép toán tức thời với 3 Pods và 120%/50%:

\[
\lceil 3 \times 120/50 \rceil = \lceil 7.2 \rceil = 8
\]

Nhưng `maxReplicas: 5` và scale-up policy làm số desired thực **không thể vượt 5** theo HPA này. Không kỳ vọng một kỳ reconcile lập tức tạo 8 Pods.

### 18.4. Sau khi tải kết thúc

Job hoàn thành hoặc bị deadline giới hạn. CPU metrics của app thường giảm sau đó (nếu không có background load). HPA có thể giảm replicas **dần dần** vì scale-down stabilization window và policy giảm tối đa 1 Pod mỗi 60 giây.

```bash
kubectl -n autoscaling-lab get jobs,pods,hpa

kubectl -n autoscaling-lab logs job/hpa-load
```

Nếu Job đã bị TTL cleanup thì log có thể không còn. Quan sát controller events/metrics trong lúc Job hoạt động nếu cần evidence.

### 18.5. Nếu HPA không scale, đó chưa chắc là bug

Kiểm:

1. `kubectl top pods -l app=hpa-demo` có CPU usage không?
2. CPU request của app có đúng không?
3. CPU workload có thật sự tăng trong khoảng sample không?
4. `describe hpa` có `FailedGetResourceMetric` hay other Conditions?
5. HPA có chạm `maxReplicas` hoặc bị stabilization/policies hạn chế?
6. Load generator Job có được schedule, request tới Service có đi qua EndpointSlice Ready?
7. Có admission/resource quota giới hạn số Pods?
8. Container CPU limit thấp hoặc node resources ảnh hưởng measurement ra sao?

**Không chỉnh trực tiếp HPA target thành 1% để “ép nó scale” trên cluster shared**. Mọi thử nghiệm scale phải trong giới hạn đã được phê duyệt.

---

## 19. Đọc trạng thái: HPA mong muốn, Deployment thực tế và node capacity

Một checklist quan sát:

```bash
kubectl -n autoscaling-lab get hpa hpa-demo -o wide

kubectl -n autoscaling-lab get deployment hpa-demo -o wide

kubectl -n autoscaling-lab get replicasets

kubectl -n autoscaling-lab get pods -l app=hpa-demo -o wide

kubectl -n autoscaling-lab get endpointslices \
  -l kubernetes.io/service-name=hpa-demo-svc -o wide

kubectl get nodes -o wide

kubectl -n autoscaling-lab get events \
  --sort-by=.lastTimestamp
```

Đọc ba con số:

| Tín hiệu | Câu hỏi |
| --- | --- |
| HPA `status.desiredReplicas` | HPA đang muốn bao nhiêu Pods? |
| Deployment desired/updated/ready/available | Có bao nhiêu Pods đã tạo và đủ sức phục vụ? |
| Node allocatable/scheduler events | Những Pod mới có nơi phù hợp để chạy không? |

### 19.1. Trường hợp HPA scale thành công nhưng ứng dụng chưa mở rộng

```text
HPA desired replicas: 5
Deployment available replicas: 2
3 Pod mới Pending:
  FailedScheduling: Insufficient cpu
```

HPA đã tăng số bản sao mong muốn. Node autoscaler có thể cần cấp node, **nếu** có nodepool phù hợp. Trong khi chờ, throughput thực vẫn chủ yếu từ 2 available Pods.

### 19.2. Trường hợp đủ nodes nhưng app vẫn lỗi

```text
HPA desired: 5
All Pods Running
All Pods Ready
HTTP error rate tăng
```

Khả năng:

- DB connection pool đã quá tải vì mỗi replica mở thêm connections.
- Backend rate limit/queue bị nghẽn.
- CPU throttling mỗi Pod.
- HTTP requests không cân bằng, hot shard/sticky sessions.
- Memory leak, GC pauses, OOM.
- Ứng dụng Ready nhưng không healthy về SLO.

Autoscaling là **công cụ capacity**, không thay troubleshooting ứng dụng/downstream dependencies.

### 19.3. Vì sao `kubectl top` chưa đủ để kết luận capacity?

`kubectl top nodes` đo **usage** ở một cửa sổ thời gian; scheduler dùng **resource requests đã được phân bổ trên từng node**.

Để xem requests của một node (nếu có quyền):

```bash
kubectl describe node NODE_NAME
```

Phần `Allocated resources` thể hiện tổng requests/limits của Pods đã schedule theo API. Thông tin có thể bao gồm overcommit limits — không suy từ tổng limits >100% rằng node đang lỗi.

---

## 20. Thực hành phân biệt thủ công: đổi replicas khác đổi resources

Bài này có thể thực hiện trong namespace lab **sau khi đã xóa HPA lab** để tránh tranh quyền trên replicas.

### 20.1. Tắt HPA quản lý replicas cho phép thử thủ công

```bash
kubectl -n autoscaling-lab delete hpa hpa-demo \
  --ignore-not-found
```

**Chỉ xóa HPA lab bạn sở hữu.** Không xóa HPA production; có thể khiến autoscaling workload dừng và capacity không còn tự thay theo tải.

### 20.2. Horizontal manual scale

```bash
kubectl -n autoscaling-lab scale deployment/hpa-demo --replicas=3

kubectl -n autoscaling-lab rollout status deployment/hpa-demo \
  --timeout=180s

kubectl -n autoscaling-lab get deployment hpa-demo

kubectl -n autoscaling-lab get pods -l app=hpa-demo -o wide
```

Kết quả:

- Deployment mong muốn 3 replicas.
- Các Pod mới vẫn lấy `resources` từ Pod template.
- Không có thao tác cấp thêm node trong lệnh này.
- Nếu capacity thiếu, Pods có thể Pending, **không phải `kubectl scale` thất bại ở API**.

### 20.3. Vertical manual adjustment qua Pod template

Ví dụ **chỉ dành cho lab**:

```bash
kubectl -n autoscaling-lab set resources deployment/hpa-demo \
  --containers=web \
  --requests=cpu=300m,memory=192Mi \
  --limits=cpu=600m,memory=384Mi
```

Lệnh `set resources` sửa **Deployment Pod template**, nên thường kích hoạt rolling update tạo Pods mới để nhận resource specification mới; đây **không** phải VPA và không được hiểu là in-place resize của các Pods hiện hữu.

Kiểm tra:

```bash
kubectl -n autoscaling-lab rollout status deployment/hpa-demo \
  --timeout=180s

kubectl -n autoscaling-lab get deployment hpa-demo \
  -o jsonpath='{.spec.template.spec.containers[0].resources}{"\n"}'

kubectl -n autoscaling-lab get pods -l app=hpa-demo -o wide
```

### 20.4. So sánh capacity sau hai thay đổi

Giả sử 3 Pods:

```text
Trước vertical adjustment:
  3 × 200m CPU request = 600m
  3 × 128Mi memory request = 384Mi

Sau:
  3 × 300m CPU request = 900m
  3 × 192Mi memory request = 576Mi
```

Số Pods **không đổi** vì resource adjustment, nhưng tổng requested capacity tăng. Scheduler có thể cần node mới nếu rollout không đặt được Pod, nhất là khi Deployment strategy cho phép surge.

### 20.5. Đưa lab về source of truth

Nếu muốn khôi phục requests ban đầu, **không** chỉ chạy:

```bash
kubectl scale --replicas=1 ...
```

vì lệnh đó chỉ đổi replicas. Cần apply lại manifest `hpa-demo-workload.yaml` hoặc dùng `set resources` để đổi container resources về giá trị mong muốn.

Nếu muốn HPA quản lý tiếp, apply lại `hpa-demo-autoscaler.yaml` **sau khi** đã xác nhận resources/metrics và không có pipeline khác tranh replicas.

---

## 21. Quan sát VPA an toàn khi addon đã tồn tại

> Phần này là **tùy chọn**. Không cài VPA CRDs hoặc controller nếu không được platform team cho phép. Mục đích là phân biệt recommendations với actual Pod resource changes, không chạy VPA Auto/Recreate trên lab nếu không có runbook.

### 21.1. Khám phá API

```bash
kubectl api-resources | grep -i verticalpodautoscaler

kubectl get verticalpodautoscalers -A
```

Nếu `unknown resource type`, cluster có thể không cài VPA. **Đây không phải lỗi Kubernetes cluster cần sửa ngay**; bài HPA/node autoscaler vẫn có ý nghĩa độc lập.

### 21.2. Manifest VPA `Off` chỉ đề xuất

File `hpa-demo-vpa-recommendations.yaml`:

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: hpa-demo-vpa
  namespace: autoscaling-lab
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: hpa-demo
  updatePolicy:
    updateMode: "Off"
  resourcePolicy:
    containerPolicies:
      - containerName: web
        controlledResources:
          - cpu
          - memory
        minAllowed:
          cpu: "50m"
          memory: "64Mi"
        maxAllowed:
          cpu: "1"
          memory: "1Gi"
```

Chỉ khi CRD tồn tại và platform cho phép:

```bash
kubectl apply --dry-run=server \
  -f hpa-demo-vpa-recommendations.yaml

kubectl apply -f hpa-demo-vpa-recommendations.yaml

kubectl -n autoscaling-lab get vpa hpa-demo-vpa

kubectl -n autoscaling-lab describe vpa hpa-demo-vpa
```

Một số nơi dùng resource shortname `vpa`; nếu cluster không cung cấp, dùng tên đầy đủ:

```bash
kubectl -n autoscaling-lab get verticalpodautoscaler hpa-demo-vpa -o yaml
```

### 21.3. Đọc recommendations đúng cách

Nếu VPA đã có đủ metrics/usage history, có thể xuất hiện các fields như:

```text
status.recommendation.containerRecommendations:
  containerName: web
  lowerBound: ...
  target: ...
  upperBound: ...
  uncappedTarget: ...
```

Các fields phụ thuộc VPA release. `target.cpu: 300m` chỉ là đề xuất. Với `Off`, VPA **không** tự thay Pod resources; để xác minh đọc Pod/Deployment resource fields live.

### 21.4. Khi nào không có recommendations?

- Recommender chưa đủ history.
- VPA controller/metrics pipeline chưa khỏe.
- Target Deployment chưa tạo hoặc không match.
- Data/kubelet usage không có.
- Pod chưa Ready/không đủ runtime.
- RBAC/CRD/controller compatibility lỗi.
- Recommender cần thời gian để đưa đề xuất meaningful.

Không bật `Auto` chỉ để ép recommendations xuất hiện. Chờ/kiểm controller docs và metrics.

### 21.5. Dọn đúng VPA lab

```bash
kubectl -n autoscaling-lab delete verticalpodautoscaler \
  hpa-demo-vpa --ignore-not-found
```

Không xóa VPA production hoặc addon controller/CRDs của cluster khi làm lab này.

---

## 22. Quan sát node autoscaler mà không cố kích hoạt scale-out

Không nên tạo hàng chục Pods requests lớn trên managed cluster để xem cloud bill và node provision. Phần này **chỉ đọc** trạng thái cluster, hoặc phân tích một Pod Pending có sẵn từ lab nếu nó xuất hiện.

### 22.1. Quan sát nodes và requests

```bash
kubectl get nodes -o wide

kubectl top nodes

kubectl describe node NODE_NAME
```

`NODE_NAME` là placeholder; thay bằng tên node thật nếu có quyền.

Đọc:

- `Allocatable CPU/memory/ephemeral-storage/pods`.
- `Allocated resources` của các Pods đã schedule.
- Node conditions (`Ready`, `MemoryPressure`, `DiskPressure`).
- Taints/labels và zone/nodepool.
- Liệu node mới thực sự xuất hiện hay không trong khoảng quan sát.

### 22.2. Quan sát Pods Pending

```bash
kubectl -n autoscaling-lab get pods -o wide

kubectl -n autoscaling-lab get events \
  --sort-by=.lastTimestamp
```

Với Pod đang Pending thật:

```bash
kubectl -n autoscaling-lab describe pod PENDING_POD_NAME
```

Mẫu Events minh họa:

```text
0/2 nodes are available: 2 Insufficient cpu.
```

Điều đó gợi ý scheduler không tìm được node đủ capacity CPU theo request. **Chưa đủ chứng minh autoscaler sẽ thêm node**, vì cần nodepool phù hợp, min/max bounds, cloud quota và autoscaler health.

### 22.3. Node autoscaler không có API duy nhất chuẩn

Các môi trường có thể phơi bày:

- Cluster Autoscaler Deployment/config/logs.
- Managed Kubernetes node group auto-scaling API.
- Karpenter NodePool/NodeClaim CRDs.
- Provider-specific autoscaling policies và logs.
- Nodepool custom resources của platform.

Bạn **không** được giả định `kubectl get deployment cluster-autoscaler -n kube-system` phải có ở mọi cluster. Karpenter/managed platforms có architecture khác, kể cả namespace/CRD permissions.

### 22.4. Khi nào node mới là “thành công”?

Không chỉ khi cloud VM được cấp:

```text
Provision request accepted
  ↓
VM/instance boot
  ↓
kubelet joins cluster
  ↓
Node Ready and CNI/network working
  ↓
Pod scheduled
  ↓
Image pulled/container started
  ↓
Pod Ready
  ↓
Application traffic actually served
```

SLO của ứng dụng phụ thuộc toàn bộ chuỗi. Node boot thành công nhưng CNI DaemonSet không Ready hoặc image pull lỗi vẫn làm application không tăng khả năng phục vụ.

### 22.5. Scale-down capacity không phải bài test mặc định

Node consolidation/drain có thể evict Pods, mất `emptyDir`, ảnh hưởng PDB và PVC attachment. Để học node autoscaler, đọc nodepool policies và quan sát events là đủ; đừng giảm nodegroup min size hoặc drain production node chỉ để thấy “auto scale down”.

---

## 23. Khi autoscalers phối hợp với giới hạn và policies khác

### 23.1. Namespace ResourceQuota

Ví dụ quota có thể giới hạn:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: quota-example
  namespace: app
spec:
  hard:
    pods: "10"
    requests.cpu: "4"
    requests.memory: "8Gi"
```

Đây là **mẫu diễn giải**, không phải tài nguyên cần tạo cho lab. Nếu HPA muốn 12 Pods nhưng namespace quota `pods: "10"`, ReplicaSet có thể bị API admission từ chối tạo Pods mới.

Node autoscaler **không thể mở ResourceQuota namespace** bằng cách thêm VM. Cần phối hợp quota owner thay vì lén chỉnh min/max HPA.

### 23.2. LimitRange và admission mutation

Một LimitRange có thể đặt defaults/min/max requests/limits. Một Pod template không khai báo requests có thể được admission thêm defaults, hoặc bị từ chối. Để tính HPA CPU percentage và node scheduling, đọc **Pod thực sau admission**, không chỉ file YAML trước apply.

Nếu VPA đề xuất CPU/memory ngoài LimitRange/Quota, Pod recreation/resize có thể bị chặn theo policy.

### 23.3. Pod affinity/anti-affinity và topology spread

Một Deployment:

```text
replicas=8
podAntiAffinity required per kubernetes.io/hostname
cluster chỉ có 4 schedulable nodes phù hợp
```

Không thể đặt 8 Pods với quy tắc “mỗi node chỉ một Pod matching” trên bốn nodes. Node autoscaler có thể thêm nodes **nếu** node groups hỗ trợ constraints. Nếu nodepool max size 4 hoặc labels không phù hợp, Pods vẫn Pending.

Tương tự, topology spread constraints có thể làm Pod chờ dù tổng CPU cluster còn đủ, nếu chỉ có capacity ở zone/node không thỏa skew/policy.

### 23.4. Taints, tolerations và node selectors

Nếu Pod cần:

```yaml
nodeSelector:
  workload: gpu
```

nhưng autoscaler chỉ được phép thêm nodes:

```text
workload=general
```

thì CPU còn nhiều không giúp được. Autoscaler không thể cấp một node phù hợp nếu node template không đáp ứng labels/taints/GPU/zone requirements.

Phải thiết kế nodepools và autoscaler policies **trước** khi dựa vào HPA scale out cho workload chuyên biệt.

### 23.5. PodDisruptionBudget (PDB)

PDB hỗ trợ giới hạn một số **voluntary disruptions** qua Eviction API, quan trọng khi node drain/scale-down/upgrades. Ví dụ:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: api-pdb
  namespace: app
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: api
```

**Không nhầm PDB với HPA minReplicas**:

- HPA minReplicas là desired floor khi autoscaler đang điều khiển replicas.
- PDB giới hạn số lượng pods có thể bị eviction theo loại voluntary disruption, không trực tiếp bảo đảm mọi request hoặc bảo vệ mọi nguyên nhân mất Pod.
- PDB không chặn mọi hình thức Deployment/HPA scale-in bằng cùng semantics như `kubectl drain` Eviction API.
- Node autoscaler scale-down có thể bị PDB chặn; cần xem provider/controller behavior thực tế.

### 23.6. StatefulSet/volume topology

Nếu autoscaler thêm node ở zone khác với PVC gắn một vùng cụ thể, Pod vẫn có thể Pending vì volume node affinity hoặc attachment constraints.

Với StatefulSets, số replicas tăng còn liên quan:

- VolumeClaimTemplates/PVC provisioning.
- Storage capacity, StorageClass binding mode.
- Replica identity, quorum, membership and data replication.
- Startup order và readiness.
- Backups/disaster recovery.
- PDB và disruptions.

Một StatefulSet `replicas: 5` không có nghĩa database có khả năng phục vụ gấp 5 lần và lưu dữ liệu an toàn.

---

## 24. Custom/external metrics và KEDA: khi CPU không phản ánh tải

### 24.1. Vì sao CPU không luôn là tín hiệu đúng?

Ví dụ message consumer:

```text
Queue backlog = 100000 messages
CPU của consumers hiện tại = 20%
```

CPU thấp có thể vì consumers đang chờ external DB, network, I/O hoặc broker. Nếu công việc bị backlog, HPA CPU có thể **không scale out** dù latency SLA bị vi phạm.

Một metric phù hợp hơn có thể là:

- Queue depth / backlog per worker.
- Kafka consumer lag.
- Requests per second hoặc concurrent requests.
- Worker task duration.
- Saturation/latency signals nếu đo và xử lý ổn định.
- Custom business workload rate.

### 24.2. HPA external metrics

HPA `autoscaling/v2` hỗ trợ metric types như Resource, Pods, Object, External, ContainerResource tùy cluster API support. Với external metrics phải có adapter expose External Metrics API phù hợp.

Ví dụ conceptual (không apply ngay):

```yaml
metrics:
  - type: External
    external:
      metric:
        name: queue_messages_ready
      target:
        type: AverageValue
        averageValue: "100"
```

Mục tiêu này mang nghĩa **target khoảng 100 messages trên một replica** theo metric semantics/adapter đang cung cấp. Không phải adapter nào cũng có metric tên `queue_messages_ready`; phải cấu hình đúng source, labels, freshness, units và access.

### 24.3. KEDA có thể quản lý event-driven scale

KEDA là một addon/controller hỗ trợ nhiều event sources và có thể tạo/quản lý HPA cho những workloads phù hợp, gồm scenarios scale-to-zero khi được cấu hình.

**Không mặc định cluster có KEDA.** Khi có, cần hiểu:

- `ScaledObject` ownership của HPA.
- Authentication tới metrics/event source.
- Min/max replicas và activation thresholds.
- Polling interval, cooldown period.
- Cold start từ zero và readiness.
- Fallback policy khi metrics provider unavailable.
- Message delivery semantics/at-least-once xử lý trong ứng dụng.

Không để KEDA và HPA khác cùng tranh scale target nếu không có ownership rõ.

### 24.4. Queue backlog không sửa bottleneck của backend

Nếu consumers bị DB rate limit, scale từ 3 lên 30 có thể tăng áp lực lên DB và làm lỗi nhiều hơn. Cần áp concurrency limits, backpressure, rate limiting, retry with jitter và capacity của downstream service.

Autoscaling theo backlog/latency chỉ có ích khi **mỗi replica bổ sung có thể tạo thêm progress thực**.

---

## 25. SLO, load testing và thời gian phản ứng

### 25.1. Chọn metric liên kết với hiệu năng ứng dụng

Một autoscaler tốt nên gắn với mục tiêu:

```text
P95 request latency < 300 ms
Error rate < 0.5%
Backlog processing delay < 2 min
CPU utilization không vượt mức gây throttling kéo dài
```

Đây là các **ví dụ SLO**, không phải tiêu chuẩn chung. Với API CPU-bound, CPU có thể là proxy hợp lý cho latency; với request I/O-bound, concurrency/latency/queue là tín hiệu có thể tốt hơn.

### 25.2. Độ trễ scale-out gồm nhiều thành phần

Ước tính khái niệm:

\[
T_{\text{ready-extra-capacity}} =
T_{\text{metrics}} +
T_{\text{HPA}} +
T_{\text{Pod/scheduler}} +
T_{\text{node provisioning if needed}} +
T_{\text{startup/readiness}}
\]

Không phải các giai đoạn luôn hoàn toàn tuần tự; đây là cách tư duy về **tổng thời gian phản ứng**.

Nếu node provision mất nhiều phút còn traffic spike chỉ kéo dài 15 giây, node autoscaler có thể **không cứu được spike ngắn đó**. Cần minimum replicas/pre-warmed nodes, queues, caches, rate-limits hoặc dự báo capacity.

### 25.3. Load testing phải có giới hạn

Không tạo load generator vô hạn kiểu:

```bash
while true; do curl https://production.example.com; done
```

trên production/shared cluster. Nó có thể kích hoạt autoscaling hàng loạt, phát sinh cloud bill, gây rate limits hoặc ảnh hưởng khách hàng.

Phòng lab dùng Job có:

```yaml
parallelism: 1
activeDeadlineSeconds: 120
```

và HPA `maxReplicas: 5` là một ví dụ guardrail. Production load tests cần change window, metrics, abort criteria và coordination với SRE/platform.

### 25.4. Các dấu hiệu phải dừng thử nghiệm

- Error rate tăng liên tục hoặc request timeout ảnh hưởng người dùng.
- Node MemoryPressure/DiskPressure.
- HPA scale tới trần và Pods Pending hàng loạt.
- Cloud quota gần hết hoặc node provisioning cost vượt budget.
- Backend DB/caches/queues có dấu hiệu saturation.
- Alert security/network policy hoặc Kube API rate limits.
- Không có người giám sát hoặc rollback plan.

Không cố đẩy tải đến khi “cluster tự chữa hết” mới dừng. Autoscaling không phải cơ chế bảo vệ tuyệt đối trước mọi mức tải.

## 26. Troubleshooting: phân biệt đúng controller và nút thắt

### 26.1. Ma trận triệu chứng

| Triệu chứng | Cơ chế/lớp cần kiểm tra trước | Câu hỏi then chốt |
| --- | --- | --- |
| `kubectl get hpa` hiển thị `<unknown>` | HPA → Metrics API | metrics-server/requests/Pod readiness có hợp lệ? |
| HPA metric cao nhưng desired replicas không tăng | HPA controller/behavior | Đã chạm `maxReplicas`, tolerance, rate policy, metric lỗi? |
| HPA desired tăng, Deployment Pods vẫn ít | Deployment/ReplicaSet/API admission | Có ResourceQuota, ReplicaFailure, image/pod creation error? |
| Pod mới Pending `Insufficient cpu` | Scheduler và node autoscaler | Có nodepool tương thích, còn quota/max size không? |
| Pod Pending dù node `kubectl top` CPU thấp | Requests vs usage | Node allocatable chưa đặt theo requests còn bao nhiêu? |
| Pod Pending do taint/affinity | Scheduler/nodepool templates | Autoscaler có node type/labels/tolerations phù hợp? |
| Pod `CrashLoopBackOff` sau scale | Application | Sai config, downstream load, startup, memory? |
| Pod `OOMKilled` dù HPA đã scale | Per-Pod memory/right-sizing | Memory limit, heap leak, per-request state có đúng? |
| CPU throttling cao, latency tăng | CPU limit và app | Quota quá chặt, thêm replica có chia tải được không? |
| VPA CRD `unknown resource type` | Cluster addon | VPA có được cài/enable không? |
| VPA có target recommendation nhưng Pod requests cũ | VPA update mode | Có đang `Off`/`Initial` hoặc chưa update/recreate? |
| VPA thay Pods liên tục, availability giảm | VPA updater/constraints | Update frequency, min/maxAllowed, PDB, startup? |
| Nodepool không tăng khi CPU node cao | Node autoscaler trigger | Có Pod unschedulable hợp lệ không? |
| Nodepool tăng nhưng new Pods vẫn Pending | Scheduler/CNI/cloud | Node Ready, taints, zones, labels, CNI, image pulls? |
| Nodepool không giảm dù idle | Consolidation/drain | PDB, local data, min nodes, scheduling, cost policy? |
| HPA/replicas dao động liên tục | Feedback metrics | Metric noise, requests changed by VPA, stabilization? |
| HPA chạm max nhưng latency vẫn vượt SLO | App/backend capacity | Database, queue, memory, node saturation? |
| Càng thêm Pods càng tăng lỗi DB | Downstream | Connection pool/rate limit, throughput ceiling? |
| Autoscaler hoạt động nhưng cloud bill tăng vọt | Capacity/cost guardrails | Min/max, requests oversized, idle time, topology fragmentation? |
| Job queue dài nhưng CPU thấp | Wrong scaling metric | Backlog/lag metrics, KEDA/External Metrics cần không? |
| Scale-in làm rớt active requests | App graceful termination | SIGTERM, connection draining, readiness/termination? |

**Không đổi mọi ngưỡng cùng lúc.** Cần một giả thuyết nguyên nhân và một phép đo chứng minh việc sửa đã cải thiện throughput/latency/availability.

### 26.2. Runbook HPA không có metrics

Đọc:

```bash
kubectl -n autoscaling-lab get hpa hpa-demo -o yaml

kubectl -n autoscaling-lab describe hpa hpa-demo

kubectl -n autoscaling-lab get pods -l app=hpa-demo -o wide

kubectl -n autoscaling-lab get deployment hpa-demo \
  -o jsonpath='{.spec.template.spec.containers[*].resources}{"\n"}'

kubectl -n autoscaling-lab top pods -l app=hpa-demo

kubectl -n autoscaling-lab get events \
  --sort-by=.lastTimestamp
```

Quy trình:

1. Có HPA resource đúng namespace không?
2. `scaleTargetRef` trỏ resource và tên đúng không?
3. Deployment có Ready Pods không, hay tất cả Pending/Starting?
4. Các container liên quan có CPU requests không?
5. Metrics API có hoạt động và trả usage hợp lý không?
6. HPA conditions có báo `FailedGetResourceMetric`, `FailedComputeMetricsReplicas` hoặc lỗi cụ thể khác không?
7. Có policy/admission nào can thiệp scale subresource không?
8. Controller sync/metrics freshness có đủ thời gian chưa?

Nếu metrics-server không tồn tại, **việc tự tăng replicas thủ công chỉ là phương án vận hành tạm có phê duyệt**, không phải cách sửa HPA source metrics.

### 26.3. Runbook HPA tăng desired nhưng không tăng Ready

```bash
kubectl -n autoscaling-lab get deployment hpa-demo

kubectl -n autoscaling-lab describe deployment hpa-demo

kubectl -n autoscaling-lab get replicasets

kubectl -n autoscaling-lab get pods -l app=hpa-demo -o wide

kubectl -n autoscaling-lab get events \
  --sort-by=.lastTimestamp
```

Phân loại:

- Pod chưa được tạo: quota, admission, ReplicaSet failure, controller issues.
- Pod đã tạo nhưng Pending không được scheduler gán node: `FailedScheduling`, node constraints, resource requests.
- Pod đã được gán node nhưng tạo sandbox lỗi: CNI/IPAM/volume mounts.
- Pod ContainerCreating: image pull, volume, runtime.
- Pod Running nhưng NotReady: startup/readiness, dependencies, app.
- Pod Ready nhưng không nhận traffic: Service selector/EndpointSlice, load balancing, NetworkPolicy.

Với mỗi lớp, controller sửa phù hợp sẽ khác nhau; không chỉ giảm target CPU để “làm HPA bớt lỗi”.

### 26.4. Runbook Pod Pending do scheduling

Đọc Pod:

```bash
kubectl -n autoscaling-lab describe pod PENDING_POD_NAME
```

Và node:

```bash
kubectl get nodes -o wide
kubectl describe node NODE_NAME
```

Kiểm:

- `requests.cpu/memory/ephemeral-storage`, extended resources.
- Node `allocatable` và `Allocated resources`.
- Node selector/required affinity, taints/tolerations, topology constraints.
- Volume node affinity/PVC zone.
- Nodepool provider/max size/instance types/quotas.
- Autoscaler logs/Events theo quyền platform team.

Nếu Pod request 8Gi nhưng mọi nodepool được phép chỉ chứa Pod tối đa 4Gi, **thêm số lượng nodes nhỏ không giải quyết**. Cần đổi Pod sizing hoặc node instance size cho phù hợp.

### 26.5. Runbook VPA recommendations không được áp

```bash
kubectl -n autoscaling-lab get verticalpodautoscaler \
  hpa-demo-vpa -o yaml
```

Nếu API/resource tồn tại, xem:

- `updatePolicy.updateMode`.
- `status.recommendation`.
- Pod spec resources hiện tại.
- VPA updater/admission controller healthy.
- Resource policies min/maxAllowed.
- VPA Events, PDB, quota, controller-specific rejection.
- Update có yêu cầu recreate Pod hay hỗ trợ in-place resize hay không.

Với `Off`, **không áp recommendation là kết quả đúng**. Đừng sửa thành `Auto` rồi tạo gián đoạn không có runbook.

### 26.6. Runbook node autoscaler không phản ứng

Hỏi trước tiên:

> **Có Pods mới thực sự *unschedulable* mà một node type được phép có thể giúp được không?**

Nếu không, node autoscaler không nhất thiết cần tăng nodes.

Nếu có:

1. Đọc `FailedScheduling` reason.
2. Xác định node group/provisioner sẽ có node labels, taints, resources đáp ứng Pod.
3. Kiểm max nodes, cloud quota, regional VM availability, instance profile/IAM.
4. Kiểm storage/zone/GPU constraints.
5. Đọc autoscaler/provider events và logs theo quyền được cấp.
6. Khi node mới tạo, xem `Ready`, CNI và DaemonSets.
7. Xác nhận Pod từ Pending → Running → Ready.
8. Kiểm Cloud instance cost và provisioned-but-unused capacity.

**Không mặc định Cluster Autoscaler đọc `%CPU` ở `kubectl top node` rồi tự scale nodes.**

---

## 27. Capacity planning, chi phí và hiệu suất ba lớp

### 27.1. Requests là nền tảng chi phí hạ tầng

Giả sử:

```text
Pods: 20
CPU requests/Pod: 500m
Memory requests/Pod: 512Mi
```

Tổng requests workload:

\[
20 \times 0.5 = 10 \text{ CPU cores}
\]

\[
20 \times 512\text{Mi} = 10240\text{Mi} = 10\text{Gi}
\]

Đây là **requests**, không phải CPU/memory actual usage. Node capacity để chứa workload còn phải trừ system reservations, kube-system, DaemonSets, fragmentation, node allocatable khác với node advertised capacity và room cho rolling update.

### 27.2. HPA scale-out làm tổng requested resources tăng

Nếu từ 20 tăng thành 40 Pods:

```text
CPU total requests: 10 cores → 20 cores
Memory requests:    10Gi     → 20Gi
```

Nếu cluster không có headroom, node autoscaler có thể mua thêm nodes. Nếu app chỉ bị bottleneck ở DB, mua thêm nodes có thể tăng chi phí mà không tăng throughput.

### 27.3. VPA rightsizing có thể giảm lãng phí

Giả sử 40 Pods, mỗi Pod request 500m nhưng p95 usage/peak phù hợp chỉ cần 200m sau analysis và safety margin:

```text
Trước: 40 × 500m = 20 cores requests
Sau:   40 × 250m = 10 cores requests
```

Ví dụ thay 250m chứ không lấy p95 200m đúng bằng request để có headroom. Điều này **có thể** cho phép node autoscaler scale down capacity không còn cần, nhưng không đảm bảo:

- Node fragmentation vẫn có thể khiến Pods không gom vào ít nodes.
- Memory/storage requests có thể là giới hạn thực.
- DaemonSets và topology constraints có thể giữ nodes.
- PDB/local data có thể ngăn drain.
- Pricing model/commitments có thể làm tiết kiệm khác với số core requests.

### 27.4. Chi phí node có bước nhảy, không tỷ lệ tuyến tính hoàn toàn

Thêm 100m CPU request có thể không tốn thêm VM nếu node còn chỗ. Nhưng khi toàn bộ nodepool không còn nơi chứa một Pod mới, một **node instance nguyên chiếc** có thể phải được provision.

Ngược lại, giảm requests trên một Pod không nhất thiết làm cloud bill giảm nếu node không thể loại bỏ. Cần xem cluster packing, minimum nodecount, cost commitment và node consolidation policy.

### 27.5. Memory headroom và OOM

Memory demand có thể thay đổi đột ngột, không thể đánh giá bằng average memory usage đơn thuần. Với JVM, runtime heap, Go GC, native buffers, caches hoặc large batches, memory limits phải tính theo profile thực và failure modes.

VPA memory recommendation nên được xem cùng OOM rate, p99 memory, node memory pressure, request/limit policy và application tuning. HPA tăng replicas không xóa sự cần thiết của per-Pod memory sizing.

### 27.6. Autoscaling và Spot/preemptible nodes

Node provisioning có thể chọn Spot/preemptible capacity để tiết kiệm theo platform policy, nhưng rủi ro interruption cao hơn. Workloads cần:

- Disruption tolerance, graceful shutdown, PDB hợp lý.
- Replicas phân tán qua failure domains.
- Queue retries/idempotency.
- On-demand baseline cho SLO nghiêm ngặt.
- Pod priority/preemption policy rõ.

Đừng để autoscaler chỉ dựa vào một nguồn Spot capacity có thể biến mất khi ứng dụng cần scale-up gấp.

---

## 28. Tình huống thực tế: chọn cách tăng nào?

### 28.1. Tình huống A — API stateless bị CPU cao, cluster còn chỗ

**Tín hiệu:**

```text
API replicas=2
CPU HPA metric ~95% requests, target 60%
Pods Ready, request latency tăng
Nodes còn đủ allocatable unallocated requests
```

**Hướng hành động:** HPA có thể tăng replicas. Kiểm Service/EndpointSlice, DB capacity, load balancing và resource limits. Node autoscaler chưa nhất thiết cần thêm node nếu scheduler đặt được Pods mới.

**Không chọn:** VPA tăng CPU request ngay mà không phân tích throughput, vì điều đó có thể giảm utilization percentage nhưng không trực tiếp tăng parallel request handling.

### 28.2. Tình huống B — App một Pod, mỗi request cần nhiều memory

**Tín hiệu:**

```text
Replicas=1
Pod OOMKilled với 256Mi memory limit
Mỗi request có thể dùng 350Mi
Không thể chia nhỏ memory của một request
```

**Hướng hành động:** Xem memory leak vs legitimate peak, tăng per-Pod memory resources/limit và node capacity phù hợp. VPA có thể cho recommendation; nếu tự cập nhật phải review restart/resize semantics.

**Không chọn:** Tăng replicas lên 10 rồi giữ memory limit 256Mi nếu mỗi Pod vẫn OOM cho cùng kiểu request.

### 28.3. Tình huống C — HPA tăng replicas, Pod Pending

**Tín hiệu:**

```text
HPA desired=8
Deployment Ready=4
4 Pods Pending: Insufficient cpu
```

**Hướng hành động:** Xem scheduler requests, node groups và node autoscaler. Nếu có node type phù hợp và quota, provisioning thêm node có thể giúp. Cân nhắc right-sizing requests nếu đang quá cao và node capacity bị lãng phí.

**Không chọn:** Tăng HPA `maxReplicas` 8 lên 100 khi Pod mới chưa schedule được.

### 28.4. Tình huống D — Node CPU 90%, không có Pod Pending

**Tín hiệu:**

```text
Nodes CPU usage ~90%
No unschedulable Pods
All workloads have fixed replicas
```

**Giải thích:** Node autoscaler kiểu CA có thể không tự scale vì không có nhu cầu Pod mới unschedulable.

**Hướng hành động:** Xác định workload SLO/CPU pressure. Có nên có HPA để tạo replicas mới? Có cần điều chỉnh limits/requests hoặc application performance? Nếu workload có tải cố định phù hợp, không nhất thiết tăng node.

### 28.5. Tình huống E — Node CPU thấp, Pod Pending vì requests

**Tín hiệu:**

```text
Node actual CPU=20%
Node allocated CPU requests=95%
New Pod CPU request=500m
```

**Giải thích:** Scheduler dùng requests/allocatable, không chỉ current usage.

**Hướng hành động:** Review oversized requests bằng VPA recommendations/capacity profiling; hoặc node autoscaler bổ sung capacity nếu yêu cầu hợp lý. Không thay scheduler logic bằng câu “node có 80% CPU đang rảnh”.

### 28.6. Tình huống F — Message consumer backlog cao, CPU thấp

**Tín hiệu:**

```text
Queue backlog=200000
Consumer CPU=15%
DB requests bị rate-limit
```

**Hướng hành động:** Kiểm bottleneck DB, queue semantics, retry, concurrency. HPA theo CPU không đủ; backlog metric/KEDA hoặc external metric có thể phù hợp **sau khi** xác nhận thêm consumers tạo progress và không đè DB.

### 28.7. Tình huống G — VPA làm HPA dao động

**Tín hiệu:** HPA dùng CPU utilization, VPA Auto tăng CPU requests, HPA giảm replicas rồi traffic mỗi Pod tăng, VPA lại đề xuất mới.

**Hướng hành động:** Tách metrics/control loops, ví dụ VPA `Off` cho recommendation và HPA theo CPU với requests do PR quản lý; hoặc HPA theo external metrics còn VPA điều chỉnh resources có guardrails. Không để controllers tự thao tác mà không có owner.

### 28.8. Tình huống H — Node mới không làm Pod Ready

**Tín hiệu:**

```text
Cloud instance provisioned
Node Ready=True
Pod ContainerCreating: mount volume failed
```

**Hướng hành động:** Điều tra CSI/zone/PVC/volume attachment. Node autoscaler đã giải quyết hạ tầng compute, nhưng volume constraints làm Pod chưa chạy được. Không tiếp tục thêm nodes vô hạn.

### 28.9. Tình huống I — Scale-in làm rớt requests

**Tín hiệu:** Traffic giảm, HPA scale in nhanh, gRPC streams bị disconnect.

**Hướng hành động:** Tune HPA scale-down stabilization/rate, Pod terminationGracePeriodSeconds, preStop/graceful shutdown, readiness/EndpointSlice integration và client retries. Nếu app có long-lived sessions, cần architecture phù hợp.

### 28.10. Tình huống J — HPA scale tới max nhưng tổng latency vẫn tăng

**Tín hiệu:**

```text
HPA replicas=10/10
All Pods Ready
DB latency p99 tăng
```

**Hướng hành động:** Điều tra downstream capacity; tăng HPA max có thể làm tệ hơn. Sử dụng backpressure/rate limit/cache/batching. Cân nhắc VPA cho DB nếu chính resource của DB Pod thiếu, hoặc scaling DB theo kiến trúc riêng.

### 28.11. Tình huống K — Nodepool scale down bị PDB chặn

**Tín hiệu:** Node idle nhưng Autoscaler không evict Pod vì PDB và không có replica spare.

**Hướng hành động:** Không xóa PDB chỉ để giảm chi phí. Review min replicas, rollout strategy, pod placement và PDB `minAvailable` với availability goals.

### 28.12. Tình huống L — Workload peak theo lịch

**Tín hiệu:** Mỗi ngày 9:00 traffic tăng gấp 5, node provisioning mất nhiều phút, SLO bị ảnh hưởng đầu giờ.

**Hướng hành động:** Chuẩn bị capacity trước peak bằng lịch/forecast với guardrails, minReplicas và node reservations/pre-warm theo platform support. HPA vẫn xử lý sai số nhu cầu; không kỳ vọng scale-from-zero/VM boot tức thì.

---

## 29. Bài tập tính toán và câu hỏi tự đánh giá

### Bài 1 — Phân loại thao tác

```text
A. Deployment replicas 3 → 8
B. Container CPU request 100m → 300m
C. Nodegroup desired nodes 2 → 4
```

**Đáp án:** A là horizontal Pod scaling; B là vertical resource adjustment; C là node/cluster scaling.

### Bài 2 — Công thức HPA cơ bản

```text
CurrentReplicas=4
Average CPU utilization=90%
Target utilization=60%
```

**Đáp án:** \(\lceil 4 \times 90/60 \rceil = 6\) replicas trước các giới hạn/behavior.

### Bài 3 — HPA scale in

```text
CurrentReplicas=8
Current metric=25%
Target=50%
```

**Đáp án:** Kết quả toán học 4 replicas. Actual HPA có thể trì hoãn do stabilization/tolerance/policies.

### Bài 4 — Requests CPU và usage

```text
CPU request=200m
CPU limit=800m
CPU usage=140m
```

**Đáp án:** HPA CPU utilization theo request là 70%, không phải 17,5%.

### Bài 5 — CPU utilization vượt 100%

```text
CPU request=100m
Actual CPU usage=150m
```

**Đáp án:** 150% request là có thể, vì CPU request không phải CPU limit.

### Bài 6 — Node requests vs actual CPU

```text
Node allocatable CPU=2000m
Already allocated CPU requests=1850m
Actual CPU usage=300m
New Pod CPU request=500m
```

**Đáp án:** Chỉ còn 150m allocatable theo requests, Pod có thể Pending dù CPU actual thấp.

### Bài 7 — HPA desired và ready

```text
HPA desired=10
Deployment Ready=6
```

**Đáp án:** Không được báo ứng dụng có 10 ready replicas. Phải xem Pending/NotReady Pods, Events, node capacity và endpoints.

### Bài 8 — HPA và node autoscaler ai tạo Pods?

**Đáp án:** HPA thay desired replicas; Deployment/ReplicaSet controllers tạo Pods; node autoscaler thêm nodes, không trực tiếp quyết định Deployment replicas.

### Bài 9 — CPU cao trên node có luôn làm node auto-scale?

**Đáp án:** Không. CA theo unschedulable Pod pressure thường cần Pods không đặt được phù hợp với node group để scale out.

### Bài 10 — VPA Off dùng cho việc gì?

**Đáp án:** Quan sát resource recommendations mà không chủ động thay resources của running Pods.

### Bài 11 — VPA Auto có luôn resize in-place không?

**Đáp án:** Không. Phụ thuộc VPA release, Kubernetes feature, policy và resource type; có thể phải recreate Pod.

### Bài 12 — VPA tăng CPU request, HPA CPU utilization phản ứng thế nào?

**Đáp án:** Với CPU usage như cũ, % utilization so với request giảm, có thể làm HPA muốn giảm replicas; cần tránh feedback loop.

### Bài 13 — CPU limit quá thấp, Pods throttled

**Đáp án:** Kiểm CPU throttling/application, sửa per-Pod limit/requests nếu hợp lý hoặc thêm replicas nếu traffic parallelizable; tăng node alone không xóa limit mỗi Pod.

### Bài 14 — Một request cần 1Gi RAM nhưng Pod limit 512Mi

**Đáp án:** Tăng số replicas không làm một Pod xử lý được request cần 1Gi; cần per-Pod memory/architecture và node type phù hợp.

### Bài 15 — `minReplicas=2` có đảm bảo 2 Pods Ready không?

**Đáp án:** Không. Chỉ là desired minimum của HPA; Pod có thể Pending/NotReady/CrashLoop.

### Bài 16 — KEDA scale-to-zero có phải mặc định của HPA CPU?

**Đáp án:** Không. KEDA là addon/event-driven implementation; HPA resource CPU cổ điển không tự scale từ zero khi không có Pod metrics.

### Bài 17 — Queue backlog cao, CPU thấp

**Đáp án:** Xem backlog/lag metric và downstream bottleneck; CPU HPA có thể không phù hợp.

### Bài 18 — Pods Pending vì zone-bound PVC

**Đáp án:** Node autoscaler chỉ giúp nếu có node type/zone compatible và storage attach/provision hoạt động; thêm node bất kỳ zone không đủ.

### Bài 19 — Namespace quota giới hạn 5 Pods, HPA muốn 10

**Đáp án:** HPA có thể tăng desired nhưng ReplicaSet bị quota chặn; node autoscaler thêm node không nới quota.

### Bài 20 — HPA và manual `kubectl scale` chạy cùng lúc

**Đáp án:** Hai nguồn tranh scale target; HPA có thể ghi đè số replicas thủ công. Cần một owner.

### Bài 21 — Rollout Deployment resource requests tăng

**Đáp án:** Thay Pod template thường tạo Pod revision mới; có thể gây surge và Pending do resources, không phải VPA in-place resize.

### Bài 22 — 10 Pods × 250m CPU requests

**Đáp án:** 2500m = 2,5 CPU cores tổng requested, chưa cộng Pods khác và node overhead.

### Bài 23 — 20 Pods × 512Mi memory requests

**Đáp án:** 10240Mi = 10Gi tổng memory requested.

### Bài 24 — PDB có thay HPA minReplicas không?

**Đáp án:** Không. PDB liên quan một số voluntary disruptions; HPA điều chỉnh desired replicas.

### Bài 25 — VPA suggestions target=300m, Pod request vẫn 100m

**Đáp án:** Recommendation chưa được áp hoặc mode `Off`/`Initial`; kiểm policy, updater/admission/in-place/recreate support. Đây không tự chứng minh VPA hỏng.

### Bài 26 — Vì sao 80% node CPU usage không đủ để chứng minh thiếu chỗ?

**Đáp án:** Scheduler tính requests theo từng node, ngoài CPU còn memory, node pods, taints/affinity, volumes và system reservations.

### Bài 27 — Node autoscaler thêm nodes nhưng Pods không Ready

**Đáp án:** Kiểm Node Ready/CNI, Pod scheduling, volume, image pull, startup, readiness và Service endpoints; hạ tầng chưa đồng nghĩa app đã phục vụ.

### Bài 28 — HPA scale tới max, DB bắt đầu rate-limit

**Đáp án:** Nút thắt có thể ở downstream; tăng maxReplicas gây thêm áp lực, cần giới hạn concurrency, backpressure và DB capacity.

### Bài 29 — VPA memory recommendation tốt nhưng cần downtime zero

**Đáp án:** Kiểm hỗ trợ in-place resize/PDB/replicas, chọn update mode, readiness và controlled rollout; nếu không có hỗ trợ an toàn, dùng `Off` và kế hoạch rollout thích hợp.

### Bài 30 — Chọn metric cho HTTP API và queue worker

**Đáp án:** HTTP API có thể dùng CPU/QPS/concurrency/latency theo profile; queue worker có thể dùng backlog/lag per worker và throughput; cần đảm bảo metric phản ánh thực tế bottleneck.

### Bài 31 — Scale-in nhưng node không giảm

**Đáp án:** Nodes có thể vẫn cần cho workload khác, PDB, min size, fragmentation, PV topology hoặc consolidation policy; HPA scale-in không bắt node autoscaler phải xóa nodes ngay.

### Bài 32 — Production load test cần những giới hạn nào?

**Đáp án:** Change approval, max replicas/nodepool, request rate/duration, error budget, cloud cost, abort criteria, observability và rollback.

---

## 30. Checklist triển khai autoscaling production

### 30.1. Trước khi cấu hình HPA/VPA/node autoscaler

| Hạng mục | Kiểm tra |
| --- | --- |
| **Mục tiêu SLO** | Latency/error/backlog goals là gì? |
| **Workload architecture** | Stateless/parallelizable? Stateful quorum? Side effects? |
| **Metrics** | CPU/resource metrics hay custom/external? Freshness, labels, units? |
| **Requests/limits** | CPU/memory/ephemeral resources hợp lý? |
| **HPA ownership** | Có workflow khác ghi `.spec.replicas` không? |
| **HPA min/max** | Phù hợp capacity, cost và resilience không? |
| **HPA behavior** | Scale-up/down rate/stabilization cho traffic pattern? |
| **Readiness/startup** | Replica mới thực sự có thể nhận traffic đúng lúc? |
| **Graceful scale-in** | SIGTERM, long-lived requests, connection drain, retries? |
| **VPA support** | VPA installed? Update mode? Recreate/in-place behavior? |
| **HPA+VPA compatibility** | Có tranh CPU requests/metric denominator không? |
| **Node autoscaler** | Nodepool types, min/max, quotas, IAM, zones, constraints? |
| **Scheduling** | Node selectors/taints, affinity/topology, PVCs, GPU? |
| **Quotas/PDB** | ResourceQuota/LimitRange/PDB có chặn các operations? |
| **Dependencies** | DB/cache/broker có chịu được số connections/requests mới? |
| **Cost** | Node reservations, cloud quotas, spot interruptions, budgets? |
| **Observability** | HPA desired, Deployment Ready, Pending reasons, node count? |
| **Rollback** | Ai dừng load/rollback HPA/rightsizing/node policy khi lỗi? |

### 30.2. Quy trình rollout an toàn

```text
1. Ghi baseline throughput/latency/CPU/memory/saturation
2. Xác nhận CPU requests/limits và metrics pipeline
3. Test workload scale-out thủ công trong staging có capacity
4. Tạo HPA min/max và behavior có guardrails
5. Test tải bounded, so HPA desired với Ready Pods
6. Kiểm Node scheduling và node autoscaler constraints/quotas
7. Đánh giá VPA recommendation mode Off theo dữ liệu dài hơn
8. Thay per-Pod resources có review và rollout/resize plan rõ
9. Test scale-in, graceful shutdown, PDB và dependency behavior
10. Gắn alert cho HPA stuck, Pending, OOM, saturation và cost
11. Đưa manifest/owner vào GitOps source of truth
12. Ghi runbook, on-call và fail-forward/rollback criteria
```

### 30.3. Các tín hiệu nên alert

- HPA `ScalingActive=False` hoặc mất metrics kéo dài.
- HPA `desiredReplicas == maxReplicas` trong khi latency/error/backlog vẫn cao.
- Khoảng cách lớn kéo dài giữa desired và available replicas.
- Pods `Pending`/`FailedScheduling` nhiều hơn ngưỡng.
- Nodepool ở max size hoặc provisioning failures/cloud quota.
- `OOMKilled`, CPU throttling, restarts hoặc memory pressure.
- Deployment readiness/rollout stalled.
- VPA updater gây excessive evictions hoặc recommendations out of policy.
- Node scale-down/drain bị PDB/local storage constraints trong thời gian dài.
- Cloud cost và số nodes tăng bất thường.
- Backend DB/broker/queue latency/rate limits tăng khi application scale-out.

**Một con số CPU target không thay thế SLO dashboard.** Autoscaling có thể đang đạt metric mà người dùng vẫn gặp latency cao.

---

## 31. Cleanup lab: chỉ xóa tài nguyên đã tạo

> Trước khi cleanup, kiểm tra context/namespace. **Không dùng `kubectl delete ... --all` ở namespace dùng chung hoặc production.** Đảm bảo namespace `autoscaling-lab` được tạo riêng cho bài học và không có tài nguyên người khác.

### 31.1. Xem trạng thái và tài nguyên

```bash
kubectl config current-context

kubectl -n autoscaling-lab get hpa
kubectl -n autoscaling-lab get deployment,service,job,pods

kubectl -n autoscaling-lab get verticalpodautoscalers
```

Nếu VPA API không được cài, dòng `get verticalpodautoscalers` có thể báo loại resource không tồn tại, **không cần sửa cluster** chỉ để cleanup.

### 31.2. Dừng Job/load trước

```bash
kubectl -n autoscaling-lab delete job hpa-load \
  --ignore-not-found
```

Xóa Job có thể dừng/cleanup Pod do Job quản lý theo Kubernetes cascade semantics. Chỉ xóa Job đúng tên lab.

### 31.3. Xóa HPA hoặc VPA của lab nếu tồn tại

```bash
kubectl -n autoscaling-lab delete hpa hpa-demo \
  --ignore-not-found
```

Nếu cluster có VPA và bạn thực sự tạo:

```bash
kubectl -n autoscaling-lab delete verticalpodautoscaler \
  hpa-demo-vpa --ignore-not-found
```

Nếu VPA CRD không tồn tại, bỏ qua lệnh VPA. Không xóa VPA controller hoặc CRD của toàn cluster.

### 31.4. Xóa Deployment và Service lab

```bash
kubectl -n autoscaling-lab delete deployment hpa-demo \
  --ignore-not-found

kubectl -n autoscaling-lab delete service hpa-demo-svc \
  --ignore-not-found
```

Nếu không chắc resource thuộc lab, kiểm metadata/owner và dừng, không xóa nhầm workload ứng dụng.

### 31.5. Xóa namespace theo ownership

Chỉ khi namespace `autoscaling-lab` là **namespace riêng bạn tạo và đã xác nhận không có tài nguyên cần giữ**:

```bash
kubectl delete namespace autoscaling-lab
```

`kubectl get all` không liệt kê đầy đủ mọi loại resource namespaced. Có thể còn Secret/PVC/ConfigMap; cần kiểm tra trước nếu môi trường lab dùng chung. Không xóa nodepool vì lab HPA không cần thay nodepool.

### 31.6. Cleanup không phải rollback của production

Trên production, HPA/VPA/nodepool có source of truth và ownership riêng:

- Xóa HPA có thể khiến app ngừng scale tự động.
- Scale Deployment xuống không nhất thiết sửa Pod resources.
- Xóa VPA Auto có thể giữ lại Pods với resources đã được thay theo một lần cập nhật trước đó.
- Giảm nodepool có thể ảnh hưởng workload data/availability.
- Cloud autoscaler có thể tự reconcile lại node count theo policy.

Vì vậy rollback production cần change management, monitoring và review; không sao chép lệnh cleanup lab sang production.

---

## 32. Tổng kết: chọn đúng “tăng cái gì?”

### 32.1. Bảng ghi nhớ

| Nếu thấy... | Kiểm tra cơ chế trước | Điều cơ chế **không** tự làm |
| --- | --- | --- |
| API có thể phục vụ song song nhưng tải/CPU mỗi Pod cao | HPA tăng replicas | Không tăng CPU/memory request mỗi Pod |
| Một Pod bị OOM hoặc requests/limits sai | VPA/rightsizing per Pod | Không cấp node mới, không sửa memory leak |
| Pods không được schedule vì thiếu capacity có thể bổ sung | Node autoscaler | Không tự tăng Deployment replicas |
| Node CPU cao nhưng không có unschedulable Pod | HPA/application profile | CA không bắt buộc tăng node |
| HPA desired nhiều nhưng ready ít | Scheduler, quotas, startup/health, node autoscaler | HPA không bảo đảm Pods Ready |
| Queue lag cao, CPU thấp | Custom/external metrics, KEDA nếu được cài | CPU HPA không thấy backlog theo mặc định |
| Scale-out làm DB quá tải | Downstream capacity, rate limit, architecture | Thêm replicas không nâng DB throughput |
| Nodes không giảm sau HPA scale-in | PDB, packing, min size, zone, consolidation | HPA không trực tiếp xóa nodes |

### 32.2. Quy trình chọn hình thức mở rộng

```mermaid
flowchart TD
    START["Workload không đạt SLO hoặc cần nhiều capacity?"] --> A{"Mỗi Pod đủ CPU/RAM để chạy khỏe?"}
    A -->|"Không: OOM/throttling/request sai"| V["Right-size Pod resources: VPA hoặc manual change"]
    A -->|"Có"| B{"Có thể xử lý song song bằng thêm replicas?"}
    B -->|"Có"| H["HPA / event-driven scale"]
    B -->|"Không"| ARCH["Tối ưu app, vertical capacity, shard/architecture"]
    H --> C{"Pods mới có schedule & Ready?"}
    V --> C
    C -->|"Không, thiếu node capacity có thể bổ sung"| N["Node autoscaler + nodepool provisioning"]
    C -->|"Không, lý do khác"| FIX["Debug quota/affinity/PVC/CNI/image/readiness"]
    C -->|"Có"| SLO["Đo lại latency, errors, throughput và cost"]
    N --> C
    SLO --> D{"SLO đạt và cost hợp lý?"}
    D -->|"Có"| DONE["Duy trì monitoring, guardrails"]
    D -->|"Không"| START
```

### 32.3. Sáu nguyên tắc quan trọng nhất

1. **HPA thay số Pods, VPA thay kích thước resources mỗi Pod, node autoscaler thay năng lực nodes.**
2. **Metrics CPU utilization của HPA lấy request làm mẫu số**; request sizing là một phần của việc thiết kế HPA.
3. **Node autoscaler thường phản ứng với unschedulable Pod demand**, không đơn thuần với CPU usage cao.
4. **Desired replicas không phải Ready replicas**, và Ready replicas chưa chắc đảm bảo app SLO nếu dependency bị nghẽn.
5. **HPA và VPA cần phối hợp metric/ownership**; cùng thao tác CPU requests và CPU-utilization HPA có thể tạo vòng lặp.
6. **Autoscaling cần application readiness, resource requests đúng, scheduling constraints khả thi, SLO/cost guardrails và rollback plan**.

**Kết luận:** Khi hiệu năng giảm, đừng phản xạ tăng node hoặc tăng replicas ngay. Hãy tìm đúng nút thắt: **cần thêm worker song song**, **mỗi worker cần nhiều CPU/RAM hơn**, hay **cluster thiếu node capacity để đặt những worker đó**. Ba cơ chế Kubernetes phản hồi trên ba tầng khác nhau, được kết nối qua metrics, controllers, scheduler và kubelet. Một hệ thống autoscaling đáng tin phải đưa Pods tới trạng thái Ready, bảo vệ application/downstream và cân bằng tốc độ phản ứng với chi phí, chứ không chỉ tạo ra nhiều đối tượng Kubernetes hơn.

### Tài liệu tham khảo

- [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — Cơ chế HPA, công thức, readiness, behavior và metrics.
- [Kubernetes — HPA Walkthrough](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/) — Deployment/Service và CPU-load thực hành.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — CPU/memory requests, limits, scheduling và resource behavior.
- [Kubernetes — Assign CPU Resources](https://kubernetes.io/docs/tasks/configure-pod-container/assign-cpu-resource/) — CPU requests/limits, throttling và kiểm tra.
- [Kubernetes — Assign Memory Resources](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/) — Memory limits và OOM.
- [Kubernetes — Node Autoscaling](https://kubernetes.io/docs/concepts/cluster-administration/node-autoscaling/) — Năng lực nodes và nguyên tắc scaling.
- [Kubernetes Autoscaler Project](https://github.com/kubernetes/autoscaler) — Cluster Autoscaler, VPA và tài liệu implementation/version.
- [Vertical Pod Autoscaler](https://github.com/kubernetes/autoscaler/tree/master/vertical-pod-autoscaler) — VPA components, policies và recommendations.
- [Kubernetes — Pod Scheduling](https://kubernetes.io/docs/concepts/scheduling-eviction/kube-scheduler/) — Scheduler và placement.
- [Kubernetes — Pod Disruption Budgets](https://kubernetes.io/docs/tasks/run-application/configure-pdb/) — Disruption constraints khi drain/scale-down.
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — Quotas ảnh hưởng số Pods và resources.
- [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — Per-Pod/container resource defaults và bounds.
- [Kubernetes — Metrics APIs](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/) — Resource metrics pipeline.
- [Metrics Server](https://github.com/kubernetes-sigs/metrics-server) — Kubernetes resource metrics API implementation.
- [KEDA Documentation](https://keda.sh/docs/) — Event-driven autoscaling khi addon được cài đặt.
- [Karpenter Documentation](https://karpenter.sh/docs/) — Node provisioning/consolidation khi dùng Karpenter.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Replica counts, rollout và Pod availability.
