# MinReplicas, maxReplicas, chu kỳ điều khiển và độ trễ phản hồi

> **Chương:** Tự động mở rộng  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Trọng tâm:** Giới hạn `minReplicas`/`maxReplicas` của Horizontal Pod Autoscaler (HPA), chu kỳ đối soát của controller, cách tính replicas mong muốn và tổng độ trễ từ lúc tải thay đổi đến khi Pod mới phục vụ traffic. Kết nối với scheduling, metrics, readiness, RBAC, networking và vận hành an toàn.

Kubernetes đưa trạng thái thực tế của workload về gần **trạng thái mong muốn**. Với Deployment, ta có thể khai báo một số replicas cố định; với **Horizontal Pod Autoscaler (HPA)**, số replica mong muốn được tính từ metric và giới hạn đã cấu hình. HPA cập nhật `scale` subresource của Deployment, StatefulSet hoặc workload được hỗ trợ. Controller workload tạo/xóa Pod; scheduler, kubelet và CNI/Service hoàn thành các bước trước khi Pod thực sự nhận request.

Ba ngộ nhận thường gây sự cố:

- `minReplicas: 2` **không có nghĩa** luôn có hai Pod `Ready`: đây là **cận dưới của số replica HPA mong muốn**, không bảo đảm scheduling, probes hoặc node health.
- `maxReplicas: 8` **không bảo đảm** đủ tám Pod khi tải tăng: đây là **cận trên của quyết định HPA**, không phải khả năng capacity thực có.
- Chu kỳ HPA thường mặc định khoảng **15 giây** không có nghĩa tải tăng là có Pod mới phục vụ trong 15 giây: metrics, các controller, scheduling, image pull, startup và readiness tạo thêm độ trễ.

**Độ trễ phản hồi autoscaling** cần đo từ lúc tải tăng đến khi **capacity mới hữu dụng**, không dừng ở lúc `HPA.status.desiredReplicas` tăng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt HPA, Metrics API/metrics-server, Deployment/ReplicaSet, scheduler, kubelet, Service/EndpointSlice và node autoscaler.
2. Giải thích `minReplicas`/`maxReplicas`, biết vì sao desired/current/Ready/Available không nhất thiết bằng nhau.
3. Tính replica đề xuất từ tỉ lệ metric và target; áp min/max, tolerance và behavior policies.
4. Mô tả vòng metric sampling → HPA sync → Scale update → Pod scheduling/start → Ready → Service endpoints.
5. Phân tích phần độ trễ do metrics sampling, HPA sync, stabilization, rate limit, node provisioning, image pull, startup và readiness.
6. Hiểu CPU requests, metric missing, Pod chưa Ready và tính không chắc chắn của HPA recommendation.
7. Viết HPA `autoscaling/v2` với CPU resource metric và `behavior` an toàn.
8. Quan sát `kubectl get/describe hpa`, metrics, Events, conditions và workload availability.
9. Thực hành lab CPU có tải giới hạn và kiểm tra quá trình scale-up/scale-down mà không sửa controller toàn cluster.
10. Thiết kế ngưỡng min/max và quy trình xử lý spike/saturation dựa trên SLO, cost, workload dependencies và rollback.

## 1. HPA đứng ở đâu trong chuỗi điều phối?

### 1.1. Hai vòng điều khiển liên tiếp

~~~mermaid
flowchart TD
    LOAD["Traffic tăng/giảm"] --> POD["Pod hiện tại tiêu thụ CPU / phát metric"]
    POD --> PIPE["Metrics pipeline\nmetrics-server / custom adapter"]
    PIPE --> HPA["HPA controller\nreconcile định kỳ"]
    HPA --> SCALE["Scale subresource\nDeployment replicas"]
    SCALE --> DEP["Deployment / ReplicaSet controller"]
    DEP --> NEW["Pod được tạo/xóa"]
    NEW --> SCHED["Scheduler tìm node"]
    SCHED --> KUBE["Kubelet pull image, startup, probes"]
    KUBE --> EP["Service/EndpointSlice có endpoint Ready"]
    EP --> POD
~~~

**HPA không trực tiếp tạo Pod, không đặt Pod lên node và không làm app Ready.** Nó chọn **desired replicas**, ghi qua Scale; các thành phần khác hội tụ tiếp. Ngoài ra CPU demand, throughput và request latency là tín hiệu khác nhau; không phải mọi spike HTTP đều được phản ánh ngay trong CPU metric.

### 1.2. Ai làm gì?

| Thành phần | Trách nhiệm | Không tự bảo đảm |
| --- | --- | --- |
| **App Pods** | Phục vụ request, phát metric | Autoscaling hoặc SLO |
| **Metrics API** | Cung cấp CPU/memory hoặc custom/external metrics | Metric luôn đầy đủ và mới |
| **HPA controller** | Tính desired replicas, ghi Scale | Pod sẵn sàng tức thời |
| **Deployment/ReplicaSet** | Tạo/xóa Pod theo replicas | Node đủ capacity |
| **Scheduler** | Chọn node theo requests, affinity, taints, topology, PVC | Cấp node mới |
| **Kubelet/runtime** | Pull image, run container, probes | App đã warm-up |
| **Service/EndpointSlice** | Đưa traffic tới endpoints phù hợp | Backend xử lý đúng nghiệp vụ |
| **Node autoscaler/provisioner** | Bổ sung/thu hồi node theo nhu cầu/khả năng | Đủ capacity trong thời gian cố định |

HPA mở rộng **Pod replicas**, khác node autoscaling. Nếu HPA yêu cầu 8 nhưng chỉ đủ chỗ cho 4 Pods, scheduler không thể biến `maxReplicas` thành tài nguyên node thực.

### 1.3. Scale target và ownership

~~~yaml
scaleTargetRef:
  apiVersion: apps/v1
  kind: Deployment
  name: checkout-api
~~~

HPA tương tác với workload qua `scale` subresource. Target phải tồn tại, ở **cùng namespace** với HPA và hỗ trợ scale. Tránh hai HPA cùng quản một target; tránh GitOps/Helm định kỳ ép `spec.replicas` về con số khác HPA. Khi có HPA, quản lý ownership của replicas rõ ràng trong manifests và công cụ deploy.

### 1.4. Horizontal, vertical và node scaling

- **HPA:** thay đổi số Pod theo metric.
- **VPA:** quản lý/gợi ý resource requests/limits tùy chế độ và cài đặt; có nguy cơ xung đột phản hồi với HPA nếu cùng dùng CPU/memory utilization.
- **Node autoscaling:** bổ sung/giảm số node để scheduler có chỗ đặt Pods, chịu quota/cloud limits và delay cấp máy.

HPA không thay Node Autoscaler, VPA, limit/quota, NetworkPolicy hay readiness.

## 2. `minReplicas`: công suất nền và mức sẵn sàng

### 2.1. Cận dưới đúng nghĩa

~~~yaml
spec:
  minReplicas: 2
~~~

HPA thông thường sẽ không chọn desired replicas thấp hơn 2. Nhưng:

- Có thể chỉ 1/2 Pod Ready vì image pull, CrashLoopBackOff hoặc readiness lỗi.
- Hai Pod có thể cùng node/zone; muốn phân tán cần topology spread/anti-affinity.
- Một dependency như database vẫn có thể là điểm lỗi duy nhất.
- Sau khi metric thấp, HPA **không tự scale về 0** nếu min=2.

**Cận dưới replicas không đồng nghĩa bảo đảm SLO hoặc số Pod Available.**

### 2.2. minReplicas tác động độ trễ khi tải tăng

~~~text
T0: chỉ 1 Pod Ready
T1: traffic tăng gấp 5
T2: metrics mới phản ánh tải
T3: HPA đề xuất thêm Pods
T4: Pods được tạo, schedule, start
T5: Ready, endpoints cập nhật
~~~

**Giữa T1 và T5, Pod cũ tiếp nhận tải tăng.** Min replicas cao hơn có thể giảm rủi ro latency/error khi spike, đổi lại chi phí nền tăng. Nên chọn min từ traffic baseline, p95/p99 SLO, thời gian Pod start, tải dự phòng và khả năng hỏng node, không chỉ từ chi phí tối thiểu.

### 2.3. Chọn 1, 2 hay nhiều?

| Min | Lợi ích | Đánh đổi |
| --- | --- | --- |
| **1** | Tiết kiệm tài nguyên khi idle | Dễ bị nghẽn hoặc outage khi một Pod restart |
| **2** | Có thể có năng lực dự phòng khi một Pod lỗi | Không đủ nếu cả hai cùng node/zone |
| **3+** | Tăng công suất nền và dư địa cho spike | Tốn chi phí, chưa chắc giải quyết downstream bottleneck |

Để đáp ứng mục tiêu HA, kết hợp minReplicas với PodDisruptionBudget, readiness, node/zone placement, requests, capacity và dependency reliability.

### 2.4. Default và scale-to-zero

Nếu bỏ `minReplicas`, HPA thông thường mặc định **1**. `minReplicas: 0` **không phải cấu hình CPU HPA portable**: khả năng scale-to-zero trong HPA phụ thuộc `HPAScaleToZero` feature gate/điều kiện dùng Object hoặc External metrics theo môi trường, không được bật phổ quát; CPU metric từ Pod đã scale về 0 không tự phát tín hiệu để scale trở lại. Các thiết kế event-driven như queue-based autoscaling có thể cần hệ thống/scaler riêng.

**Không giả định min=0 tự hồi sinh web API từ request sau khi tất cả Pod đã bị thu hồi.**

### 2.5. minReplicas và rolling update

HPA min=2 ràng buộc desired replicas của target, **không đảm bảo hai Pods luôn Available trong rollout**. Deployment `maxSurge` có thể tạo thêm Pod tạm, `maxUnavailable` cho phép một số Pods không Ready; quota và startup còn ảnh hưởng.

## 3. `maxReplicas`: trần quyết định HPA

### 3.1. Cận trên

~~~yaml
spec:
  minReplicas: 2
  maxReplicas: 8
~~~

Nếu phép tính khuyến nghị 12 replicas, HPA **giới hạn ở 8** theo cấu hình. Đây là hàng rào cho số replicas mà HPA quyết định, không phải bảo đảm có đủ 8 Pod Ready hoặc ứng dụng luôn xử lý nổi spike.

### 3.2. maxReplicas quá thấp hoặc quá cao

| Tình huống | Biểu hiện | Quyết định cần đánh giá |
| --- | --- | --- |
| Traffic cần ~12 Pod, max=4 | CPU vẫn cao, queue dài, HPA chạm cận max | Tăng max nếu node/quota/downstream chịu được, tối ưu app |
| Max=500 cho workload nhỏ | Metric bất thường có thể yêu cầu rất nhiều Pods, tốn node/cost | Có guardrails, quota, rate limits, capacity test |
| Max=8 nhưng node chỉ đủ 3 | HPA desired có thể là 8, Pod Pending | Node autoscaler, quota, affinity, storage và Events |
| Max=8 trong RollingUpdate | Pod objects có thể >8 tạm do `maxSurge` | Phân biệt Pod objects với HPA desired |

**maxReplicas không bảo vệ downstream mặc định**: thêm 20 frontend Pods có thể tăng đồng thời số DB connections hoặc request tới API đối tác và làm hệ thống nghẽn nặng hơn.

### 3.3. Điều kiện hợp lệ

`maxReplicas` là cận trên bắt buộc, thông thường phải là số nguyên dương và không nhỏ hơn `minReplicas`. Không thể đặt `minReplicas: 10`, `maxReplicas: 5` rồi kỳ vọng controller tự suy diễn thứ tự.

### 3.4. Desired không phải Ready

~~~text
HPA desiredReplicas = 8
Deployment spec.replicas = 8
Pod objects = 5 Running + 3 Pending
Deployment availableReplicas = 4
~~~

Ba đại lượng đang mô tả **các tầng khác nhau**. Nếu Pod Pending do node, tăng `maxReplicas` không giúp. Phải xem scheduler/ResourceQuota/LimitRange/Node capacity/PVC/taints và node provisioning.

## 4. Công thức tính replicas trước khi xét độ trễ

### 4.1. Công thức nền tảng

Với một metric tính theo trung bình các Pod đang được HPA xét, công thức khái quát:

\[
\text{desiredReplicas}
= \left\lceil
\text{currentReplicas}\times
\frac{\text{currentMetricValue}}{\text{desiredMetricValue}}
\right\rceil
\]

Ví dụ HPA đang có 3 replicas, CPU utilization trung bình `80%` so với target `60%`:

\[
\left\lceil 3\times\frac{80}{60}\right\rceil
= \lceil4\rceil=4.
\]

Đây là **đề xuất sơ bộ**, chưa xét tolerance, missing metrics, Pod chưa Ready, cận min/max, `behavior` và khả năng metrics/scale API. HPA thực không đơn giản lấy một phép chia rồi tạo đủ Pods ngay.

### 4.2. CPU utilization là phần trăm CPU requests

Trong HPA Resource CPU với `target.type: Utilization`, mức `60%` nghĩa là CPU sử dụng trung bình theo tỷ lệ **requests CPU của containers/Pods có liên quan**, không phải “60% toàn bộ CPU node” hay “60% CPU limits”.

Ví dụ container:

~~~yaml
resources:
  requests:
    cpu: 100m
    memory: 64Mi
  limits:
    cpu: 500m
    memory: 128Mi
~~~

Nếu process thực sử dụng trung bình `180m CPU`, utilization đối với request `100m` là:

\[
\frac{180m}{100m}\times100\%=180\%.
\]

Sử dụng vượt 100% **không phải bug**: request là đơn vị bảo đảm scheduling chứ không phải trần cứng; limit `500m` giới hạn tương đối thông qua CPU throttling. Vì vậy HPA target `60%` trên request quá nhỏ có thể scale rất mạnh ngay khi workload còn cách xa limit.

### 4.3. CPU requests là điều kiện quan trọng

Đối với HPA CPU utilization, cần requests CPU phù hợp cho các container thuộc Pod được đo. Nếu một container thiếu request CPU và metric utilization không thể xác định, HPA có thể không tính được tỷ lệ mong muốn cho metric đó và báo điều kiện/Events liên quan.

~~~yaml
# Thiếu requests.cpu có thể làm CPU utilization HPA không xác định:
containers:
  - name: app
    image: example.invalid/app:1
    resources:
      limits:
        cpu: 500m
~~~

**Đừng sửa bằng cách tăng maxReplicas** khi lỗi thực là CPU requests thiếu. Hãy xem rendered workload manifest, sidecars, init-container behavior theo phiên bản, LimitRange/defaulting và HPA Events.

### 4.4. Ví dụ tăng tải

| Replicas hiện tại | Metric CPU hiện tại | Target | Công thức sơ bộ | Kết quả sơ bộ |
| ---: | ---: | ---: | --- | ---: |
| 2 | 120% | 60% | `ceil(2×120/60)` | **4** |
| 3 | 80% | 60% | `ceil(3×80/60)` | **4** |
| 4 | 150% | 60% | `ceil(4×150/60)` | **10** |
| 6 | 90% | 60% | `ceil(6×90/60)` | **9** |
| 5 | 61% | 60% | `ceil(5×61/60)` | **6** trước tolerance |

Ví dụ cuối rất quan trọng: phép toán ceil đơn thuần cho 6, nhưng với **tolerance** hiện hành, controller thường **không scale** vì tỉ lệ `61/60 ≈ 1,017` chỉ lệch ~1,7%. Đừng dự đoán hành vi chỉ từ phép ceil.

### 4.5. Ví dụ giảm tải

Giả sử `currentReplicas=8`, CPU utilization `20%`, target `60%`:

\[
\left\lceil8\times\frac{20}{60}\right\rceil
=\left\lceil2{,}67\right\rceil=3.
\]

HPA có thể đề xuất đi từ 8 xuống 3, nhưng `scaleDown.stabilizationWindowSeconds` và `policies` thường **không cho giảm tất cả ngay**. Nếu minReplicas=4, kết quả cũng không được giảm dưới 4.

### 4.6. Cắt trong khoảng [min, max]

Giả sử metric đề xuất 12 nhưng min=2, max=8, thì đích scale sau xét giới hạn là 8. Nếu đề xuất 1, cận dưới khiến đích không nhỏ hơn 2.

\[
\text{boundedReplicas}
=\min(\text{maxReplicas},
\max(\text{minReplicas},\text{rawRecommendation}))
\]

**Đây là sơ đồ suy nghĩ**, không phải toàn bộ implementation HPA: HPA còn xử lý metric chưa sẵn sàng, tolerance, stabilization, rate policies, lỗi đọc metric, và các điều kiện đặc biệt.

### 4.7. Multi-metric HPA

Với nhiều metrics (CPU + memory + custom requests-per-second chẳng hạn), HPA tính một replica recommendation cho từng metric có dữ liệu rồi thường dùng **giá trị replica lớn nhất** để đáp ứng metric đòi hỏi nhiều Pod nhất.

~~~text
CPU metric  → 4 replicas
Memory     → 6 replicas
Custom RPS → 5 replicas

Sơ bộ đề xuất = max(4, 6, 5) = 6 replicas
Sau đó xét min/max và behavior.
~~~

Nếu một metric không lấy được, controller có thể bỏ qua scale-down vì không chắc metrics lỗi sẽ đòi hỏi scale-up; trong một số tình huống **scale-up vẫn có thể xảy ra** nhờ metrics còn hợp lệ. Đừng giả định HPA “có một metric lỗi là dừng mọi scaling” hoặc “cứ lấy max hai metric còn lại và scale xuống bình thường”.

## 5. Chu kỳ điều khiển HPA: hệ thống không phản hồi liên tục từng mili giây

### 5.1. Vòng reconcile

HPA controller trong `kube-controller-manager` theo dõi/đối soát HPA theo chu kỳ. Tham số thường gặp:

~~~text
--horizontal-pod-autoscaler-sync-period=15s
~~~

**15 giây là default thường thấy**, có thể bị cluster operator thay đổi và không đồng nghĩa độ trễ đầu-cuối. Chu kỳ không đảm bảo đúng mốc clock tuyệt đối, và Metrics API cũng có khoảng lấy mẫu/độ trễ riêng.

~~~mermaid
sequenceDiagram
    participant A as App Pods
    participant M as Metrics pipeline
    participant H as HPA controller
    participant D as Deployment/ReplicaSet
    participant S as Scheduler/Kubelet
    participant E as EndpointSlice/Service
    A->>M: CPU/load trong thời gian quan sát
    M-->>H: Metric snapshot gần nhất
    H->>H: Chu kỳ reconcile, chọn recommendation
    H->>D: Cập nhật Scale/replicas
    D->>S: Tạo Pod mới
    S->>S: Schedule, pull image, startup, probes
    S-->>E: Pod đạt Ready
    E-->>A: Lưu lượng phân phối tới endpoint mới
~~~

### 5.2. Metrics sampling và HPA sync lệch pha

Giả sử metrics được công bố theo khoảng 15s và HPA kiểm tra mỗi 15s, nhưng **không đồng bộ mốc**. Spike xảy ra ngay sau lần lấy mẫu:

~~~text
00s: metrics vừa ghi mức tải thấp
01s: traffic tăng
15s: HPA đọc snapshot có thể vẫn cũ
16s: metrics mới phản ánh mức tải
30s: HPA lần sau mới đọc metric phù hợp
30s+: controller cập nhật replicas, Pods mới được tạo
~~~

Đây là **timeline minh họa**, không phải bảo đảm công thức “hai lần 15 giây”. Pipeline có thể có caching, scrape windows, resource metrics API không cập nhật ở cùng thời điểm, controller queue delays và retries.

### 5.3. Các biến số ở control plane

| Khâu | Thời gian/điều kiện phụ thuộc | Quan sát |
| --- | --- | --- |
| Metric sampling | Collector scrape/window, adapter/metrics API | Timestamp/value, Metrics API health |
| HPA sync | Controller-manager config và queue/reconcile | `kubectl describe hpa`, Events, conditions |
| Quyết định scaling | Tolerance, missing metrics, readiness, stabilization | Recommendation, desired replicas |
| Scale API update | API server availability/RBAC/conflicts | HPA `AbleToScale` và Events |
| Deployment reconcile | Controller health/rollout policy | Deployment/ReplicaSet generation/events |
| Pod scheduling | Node capacity, taints, affinity, PVC | `FailedScheduling`, Pod node assignment |
| Container startup | Image pull, init containers, secret/config, CSI | Pod status/Events |
| App readiness | Startup/readiness probes, cold cache, migration | `Ready`, availableReplicas |
| Service endpoint | EndpointSlice controller/proxy/dataplane propagation | EndpointSlice status, request success |

Một HPA đã tăng desired replicas nhưng endpoint chưa tăng **không nhất thiết là HPA thất bại**: có thể chỉ là workload chưa hoàn tất các bước sau.

### 5.4. Vì sao HPA không scale vì một burst rất ngắn?

Nếu một burst xảy ra và kết thúc giữa các windows sampling hoặc metric utilization trung bình không vượt target đủ lâu, HPA có thể **không quan sát tín hiệu cần scale**. Đó có thể là hành vi bình thường của hệ phản hồi sampled metrics. Với traffic rất đột ngột, lựa chọn khác gồm:

- Giữ `minReplicas` đủ cao để hấp thụ burst.
- Dùng queue/buffering và concurrency limits.
- HPA dựa trên metric lead indicator như queue depth hoặc concurrency khi stack hỗ trợ.
- Schedule/pre-scale theo sự kiện đã biết.
- Điều chỉnh startup, caching và requests/limits qua capacity tests.

**Không chỉ rút ngắn sync period** và kỳ vọng mọi spike được xử lý: metrics vẫn có độ trễ và Pod startup không biến mất.

## 6. Độ trễ phản hồi end-to-end: từ spike tới capacity Ready

### 6.1. Phân rã độ trễ

Khi traffic tăng lúc `T0`, thời điểm `Tready` mà Pod mới bắt đầu xử lý request phụ thuộc nhiều khâu:

\[
T_{\text{response}}
\approx
T_{\text{sample}}
+T_{\text{reconcile}}
+T_{\text{scale-update}}
+T_{\text{schedule}}
+T_{\text{startup}}
+T_{\text{readiness}}
+T_{\text{endpoint}}
\]

Đây là **mô hình phân rã để điều tra**, không phải phép cộng chính xác cho mọi hệ thống: một số khâu overlap, một số retries và rate limits khiến nhiều vòng lặp lặp lại. Nên đo timestamp thực tế theo lifecycle của request và Pod, thay vì gán giá trị cố định cho các biến.

### 6.2. Timeline minh họa với tải CPU tăng

Giả sử:

- HPA `minReplicas=2`, `maxReplicas=6`, CPU target 60%.
- Metrics pipeline quan sát theo windows, HPA sync theo chu kỳ.
- Image đã cache trên một số node, nhưng Pod mới vẫn cần khoảng thời gian khởi động.
- Cluster hiện có đủ capacity, không cần tạo node mới.

Ví dụ **giả định, không phải SLA Kubernetes**:

| Mốc | Thời gian từ T0 | Trạng thái |
| --- | ---: | --- |
| T0 | 0s | Traffic tăng mạnh; 2 Pod đang xử lý |
| Tmetric | 16s | Metric phản ánh mức CPU cao |
| Thpa | 27s | Một vòng HPA sử dụng metric mới, yêu cầu 4 replicas |
| Tcreate | 29s | Deployment/ReplicaSet tạo 2 Pod mới |
| Tschedule | 33s | Scheduler gán node |
| Tstart | 50s | Containers chạy, app đang warm up |
| Tready | 67s | Readiness OK; endpoints cập nhật |
| Tserve | 69s | Pod mới bắt đầu nhận request |

Trong ví dụ, **HPA quyết định ở giây 27 nhưng công suất hữu dụng xuất hiện khoảng giây 69**. Độ trễ phản hồi end-to-end là khoảng 69s, không phải 15s.

### 6.3. Nếu cluster không có node trống

Giả sử HPA yêu cầu 8 Pods nhưng scheduler chỉ đặt được 3. Node autoscaler có thể phải:

1. Nhận Pod Pending và quyết định cần thêm node, xét cấu hình autoscaling group/node pool.
2. Gọi cloud API/provisioner tạo máy.
3. Chờ node boot, kubelet kết nối, CNI/CSI/DaemonSets sẵn sàng.
4. Scheduler đưa Pod vào node mới.
5. Pod pull image, mount volumes, start và Ready.

Node provisioning có thể đóng góp một khoảng trễ lớn và không ổn định. Nếu quota cloud/node pool max đã đạt, Pod có thể Pending vô hạn cho tới khi cấu hình/hạ tầng thay đổi. **HPA không tự vượt cluster capacity**.

### 6.4. Nếu image lớn, startup chậm hoặc probe quá khắt khe

Một Pod có thể chạy container nhưng chưa Ready do:

- Image lớn/registry chậm hoặc pull secret/registry bị lỗi.
- Init container chờ migration/dịch vụ upstream.
- JVM/Node/Python runtime warm-up, cache load, JIT, class loading.
- Mount CSI volume chậm, secret/config projection, network bootstrap.
- Startup probe hoặc readiness probe cần thời gian/thiết lập sai.
- App cần chờ DB/cache/message queue mới nhận request được.

**Không dùng readiness probe quá dễ chỉ để giảm số giây trong biểu đồ scale**. Nếu Pod chưa phục vụ được mà báo Ready, Service có thể chuyển traffic sớm, gây 5xx. Ngược lại probe quá chặt khiến capacity mới không bao giờ được tính vào endpoint.

### 6.5. Khi Pod Ready nhưng traffic không giảm ngay trên Pod cũ

Service/EndpointSlice cập nhật và các connection/proxy khác nhau có thể gây độ trễ:

- Kết nối HTTP keep-alive cũ tiếp tục ở endpoint trước đó.
- Client-side load balancer cache thông tin backend.
- Ingress/gateway có cơ chế upstream health/proxy update riêng.
- Sticky sessions hoặc topology-aware routing phân phối không đều.
- HPA metric vẫn phản ánh window trước lúc traffic được phân phối lại.

Vì thế sau khi Pods Ready, cần quan sát **request distribution, latency, error rate, queue length**, không chỉ Pod count.

### 6.6. Tốc độ tăng replicas không đồng nghĩa tốc độ tăng throughput

Ví dụ 4 Pod mới chạy nhưng tất cả đọc cùng shared PVC RWX hoặc đồng thời mở DB connections vượt giới hạn. `desiredReplicas` và `availableReplicas` có thể tăng, nhưng throughput thực không tăng theo tỷ lệ tuyến tính.

Khi capacity test, đo:

\[
\text{Hiệu quả scale} =
\frac{\text{throughput tăng hữu ích}}
{\text{resource hoặc replica tăng thêm}}
\]

Chỉ số này là định nghĩa phân tích tự xây, không phải Kubernetes metric mặc định. Nó giúp phát hiện bottleneck downstream, lock contention, CPU throttling hoặc network/storage saturation.

## 7. Tolerance, missing metrics và Pods chưa Ready

### 7.1. Tolerance ngăn rung lắc nhỏ

HPA so tỉ số:

\[
r = \frac{\text{currentMetricValue}}{\text{targetMetricValue}}.
\]

Với tolerance mặc định thường ở mức **10%**:

~~~text
r = 1.03  → lệch khoảng 3%, thường không scale
r = 0.96  → lệch khoảng 4%, thường không scale
r = 1.50  → lệch khoảng 50%, có thể scale up
r = 0.70  → lệch khoảng 30%, có thể scale down
~~~

Tolerance là một “vùng chết” chống dao động do nhiễu metric. Giá trị cluster có thể được operator cấu hình, và khả năng thiết lập theo chiều qua `behavior` tùy phiên bản/feature. **Không giả định mọi cluster có exactly 10% hoặc mọi trường version đều giống nhau**.

### 7.2. Tolerance khác stabilization

- **Tolerance:** tỉ số metric chỉ lệch nhẹ → có thể **không đề xuất thay đổi**.
- **Stabilization:** đã có các recommendations qua nhiều vòng; dùng lịch sử để **trì hoãn giảm/tăng** theo chính sách, tránh flapping.
- **Scaling policies:** giới hạn **tốc độ thay đổi replicas** trong một khoảng `periodSeconds`.

Ba lớp có mục đích khác nhau; thêm một timeout từ công cụ bên ngoài không thay các semantics này.

### 7.3. Missing metrics làm thuật toán thận trọng

Trong một lần đọc, có thể có Pod thiếu CPU metrics vì Pod vừa tạo, Metrics API trễ hoặc sidecar chưa báo số liệu. HPA không luôn lấy trung bình đơn giản của các Pod còn metrics rồi giảm replicas mạnh.

Tư duy an toàn của thuật toán:

- Khi **scale down**, Pod thiếu metric được giả định thận trọng để giảm nguy cơ scale xuống quá sớm.
- Khi **scale up**, Pod thiếu metric và Pod chưa Ready có thể được xử lý thận trọng để không khuyến nghị tăng quá mức.
- Nếu cách tính lại làm thay đổi hướng scaling hoặc nằm trong tolerance, HPA có thể không scale.
- Metrics mất hoàn toàn hoặc không đọc được target có thể khiến `ScalingActive=False` hoặc HPA giữ nguyên replicas.

Do đó `status.currentMetrics` trong output HPA và phép tính nhẩm từ vài Pod được đo **không nhất thiết khớp chính xác quyết định cuối** khi có missing/unready Pods.

### 7.4. CPU startup: metric ban đầu không đại diện tải ứng dụng

Ứng dụng có thể tiêu thụ CPU mạnh lúc startup (JVM warm-up, load cache, compile assets), nhưng chưa sẵn sàng nhận traffic. Nếu HPA tính CPU startup như nhu cầu traffic thực, nó có thể scale thêm Pods, gây **startup storm**.

HPA có cơ chế xem xét tình trạng readiness và thời kỳ CPU initialization, thường được cấu hình ở kube-controller-manager bằng các flags như:

~~~text
--horizontal-pod-autoscaler-initial-readiness-delay
--horizontal-pod-autoscaler-cpu-initialization-period
~~~

Các default thường được Kubernetes mô tả là khoảng **30 giây** cho initial readiness delay và **5 phút** cho CPU initialization period. Đây là những khoảng xử lý đặc biệt trong thuật toán, **không phải “HPA đợi cố định 5 phút trước khi scale”**. Hành vi tùy readiness transitions, metric windows và controller configuration.

Để hạn chế CPU startup làm méo autoscaling:

- Thiết kế `startupProbe` đủ cho khởi động chậm.
- Chỉ báo `Ready` khi app thực sự nhận traffic.
- Đặt CPU requests phản ánh workload steady-state phù hợp.
- Tránh workload readiness flip liên tục.
- Quan sát metric theo từng Pod mới và startup age.

### 7.5. Memory metric có thể gây scale-down chậm

Memory utilization có tính chất khác CPU: runtime heap/cache có thể không giảm ngay sau khi traffic hạ. HPA dựa trên memory đôi khi giữ replicas cao lâu hơn mong đợi, và thêm Pod không nhất thiết giảm memory usage của Pod cũ.

Vì vậy:

- Chọn CPU nếu workload thực sự CPU-bound và có tín hiệu tương quan throughput.
- Chọn custom/external metric khi queue depth, concurrency, RPS phản ánh năng lực tốt hơn.
- Nếu dùng memory, hiểu working set, cache/GC và giới hạn metric.

**Không coi CPU utilization là thước đo duy nhất của request latency**: ứng dụng I/O-bound có thể latency cao dù CPU thấp.

## 8. Behavior: thời gian ổn định và tốc độ tăng/giảm

### 8.1. Cấu trúc HPA v2

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-hpa
  namespace: example
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-api
  minReplicas: 2
  maxReplicas: 8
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

Đây là **ví dụ cấu trúc**: chưa có Deployment `checkout-api`/CPU requests và namespace `example` có thể không tồn tại. Không apply lên workload không thuộc sở hữu. Các trường `behavior` chỉ được hỗ trợ trong phiên bản HPA API tương ứng, ở đây là `autoscaling/v2`.

### 8.2. `stabilizationWindowSeconds`

HPA lưu/quan sát history recommendations trong cửa sổ ổn định. Khi **scale down**, cơ chế thường chọn **recommendation cao hơn** trong khoảng xem xét để tránh giảm quá sớm ngay sau spike. Với **scale up**, stabilization nếu được cấu hình có thể giữ recommendation thấp hơn trong cửa sổ và giảm mức tăng bộc phát.

~~~text
T0:   HPA đề xuất 8 Pod (vừa xử lý spike)
T30:  CPU giảm, đề xuất sơ bộ 3 Pod
T60:  CPU tiếp tục thấp, đề xuất 3 Pod

scaleDown stabilizationWindowSeconds = 300
→ có thể vẫn giữ số Pod cao hơn trong giai đoạn ổn định,
  không scale về 3 ngay ở T30.
~~~

**Cửa sổ ổn định không phải sleep cố định 300s cho mọi lần giảm**: các recommendations/histories và các rate policies, số replicas hiện tại, metric input ảnh hưởng thời điểm/đích scale.

Mặc định Kubernetes thường dùng **300 giây cho scale-down stabilization** và **0 giây cho scale-up** nếu không override, tùy controller config. Điều đó giúp **scale up nhanh hơn scale down**, tránh dao động và lạnh khởi động lặp lại.

### 8.3. `policies` giới hạn tốc độ thay đổi

Trong ví dụ:

~~~yaml
scaleUp:
  selectPolicy: Max
  policies:
    - type: Pods
      value: 2
      periodSeconds: 60
    - type: Percent
      value: 100
      periodSeconds: 60
~~~

Hai chính sách giới hạn “tăng tối đa 2 Pod/60s” và “tăng tối đa 100%/60s”. `selectPolicy: Max` chọn chính sách **cho phép mức thay đổi lớn hơn** trong các chính sách, không phải áp cả hai rồi lấy mức nhỏ nhất. Với 2 Pods hiện tại, cả hai cho tăng tối đa 2; với 5 Pods, percent cho tăng tối đa 5 nên có thể tăng nhanh hơn, nhưng **không vượt maxReplicas**.

Nếu dùng `selectPolicy: Min`, chọn chính sách **ít cho phép thay đổi hơn**, giúp giới hạn scale-up chặt hơn. Giá trị `Disabled` có thể tắt scaling theo một chiều khi API/controller hỗ trợ, nhưng cần review tác động về SLO/cost.

### 8.4. Period không phải HPA sync period

~~~yaml
policies:
  - type: Pods
    value: 1
    periodSeconds: 60
~~~

Nghĩa là giới hạn **số replica thay đổi trong khoảng thời gian chính sách**, **không phải** HPA chỉ chạy một lần mỗi 60 giây. Controller có thể reconcile nhiều lần, nhưng quyết định scaling vẫn chịu rate limits dựa lịch sử scale events.

### 8.5. Ví dụ xuống thang theo từng bước

Giả sử ứng dụng đang 8 replicas, CPU thấp, HPA muốn xuống 2, cấu hình:

~~~yaml
scaleDown:
  stabilizationWindowSeconds: 180
  selectPolicy: Min
  policies:
    - type: Pods
      value: 1
      periodSeconds: 60
~~~

Ngay sau spike, stabilization có thể giữ 8; sau đó downscale có thể đi theo các bước không quá **1 Pod trong mỗi cửa sổ rate policy 60s**, cùng điều kiện metric và reconcile. Thời điểm thực không là đồng hồ chính xác mỗi 60s, và Pods bị terminate cần graceful shutdown để không cắt request.

### 8.6. Không tối ưu scale-down bằng xóa cả ổn định

Đặt `scaleDown.stabilizationWindowSeconds: 0` và cho phép giảm nhanh có thể tiết kiệm cost trong traffic mượt, nhưng cũng có rủi ro:

- Traffic dao động 30–90s gây Pod churn.
- Mỗi lần scale up phải trả lại image/startup/warm-up cost.
- Connection/draining không kịp, tăng 5xx hoặc reset.
- Nhiều Pod chia sẻ state/cache khiến cache misses tăng.
- Node autoscaler bị kích hoạt/rút node liên tục.

Hãy test với traffic patterns thực và SLO; **scale-down nhanh không đồng nghĩa tiết kiệm tổng chi phí** nếu churn làm CPU/network/storage cost tăng.

## 9. Quan sát HPA: đừng chỉ xem cột REPLICAS

### 9.1. Các lệnh chỉ đọc

~~~bash
kubectl config current-context
kubectl get hpa -A
kubectl -n TEN_NAMESPACE get hpa
kubectl -n TEN_NAMESPACE describe hpa TEN_HPA
kubectl -n TEN_NAMESPACE get hpa TEN_HPA -o yaml

kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
~~~

Thay các placeholder bằng namespace/HPA/Deployment bạn **được phép xem**. Không áp dụng/sửa HPA production để làm lab. Nếu kết quả chứa hostname, app labels hoặc metadata nhạy cảm, không chia sẻ thô ra ngoài phạm vi vận hành.

### 9.2. Các trường status hữu ích

~~~yaml
status:
  observedGeneration: 5
  lastScaleTime: "2026-11-29T00:00:00Z"
  currentReplicas: 3
  desiredReplicas: 5
  currentMetrics:
    - type: Resource
      resource:
        name: cpu
        current:
          averageUtilization: 110
          averageValue: 110m
  conditions:
    - type: AbleToScale
      status: "True"
      reason: ReadyForNewScale
    - type: ScalingActive
      status: "True"
      reason: ValidMetricFound
    - type: ScalingLimited
      status: "False"
      reason: DesiredWithinRange
~~~

Đây là **mẫu giả định** để diễn giải field, không phải output từ một cluster đang chạy. Reason/message/value và conditions có thể khác theo controller và thời điểm.

| Trường | Ý nghĩa | Cần nhớ |
| --- | --- | --- |
| `metadata.generation` | Thế hệ spec hiện tại | Không cho biết Pods Ready |
| `status.observedGeneration` | Thế hệ spec HPA đã được controller quan sát | Có thể trễ spec |
| `status.currentReplicas` | Replicas HPA báo từ target/Scale | Không đồng nghĩa Available |
| `status.desiredReplicas` | Đích HPA sau thuật toán/giới hạn/behavior tại thời điểm đó | Không đồng nghĩa số endpoint Ready |
| `status.currentMetrics` | Các giá trị metric HPA báo | Không luôn cho thấy missing metrics adjustments |
| `status.lastScaleTime` | Thời điểm thay đổi scale được ghi nhận | Không đo từ spike tới Ready |
| `AbleToScale` | Khả năng truy cập và scale target | Lỗi target/RBAC/API có thể làm False |
| `ScalingActive` | Có metric hợp lệ để ra quyết định | Metric unknown/missing có thể làm False |
| `ScalingLimited` | Có đang bị giới hạn bởi range/behavior | Phải xem reason/message, không suy đoán |

### 9.3. So sánh trạng thái của ba tầng

~~~bash
kubectl -n TEN_NAMESPACE get hpa TEN_HPA \
  -o custom-columns=NAME:.metadata.name,MIN:.spec.minReplicas,MAX:.spec.maxReplicas,CURRENT:.status.currentReplicas,DESIRED:.status.desiredReplicas

kubectl -n TEN_NAMESPACE get deploy TEN_DEPLOYMENT \
  -o custom-columns=NAME:.metadata.name,SPEC:.spec.replicas,REPLICAS:.status.replicas,READY:.status.readyReplicas,AVAILABLE:.status.availableReplicas

kubectl -n TEN_NAMESPACE get pods -l app=TEN_LABEL -o wide
~~~

Khi HPA desired=6 nhưng Deployment available=3, cần phân tích **từ Deployment xuống Pods** (scheduling, image, readiness, rollout), không chỉ điều chỉnh target 60% xuống 40%.

### 9.4. `kubectl top` và Metrics API

~~~bash
kubectl -n TEN_NAMESPACE top pods
kubectl -n TEN_NAMESPACE top pod TEN_POD --containers
kubectl top nodes
~~~

`kubectl top` dùng resource metrics từ Metrics API, cần metrics-server/adapter đang chạy và RBAC phù hợp. Nếu báo `Metrics API not available`:

- Metrics API có được đăng ký và healthy không?
- Kubelet metrics có thể thu thập không?
- Có TLS/auth/RBAC/network errors không?
- Metrics đủ thời gian xuất hiện cho Pods mới không?
- HPA dùng đúng metric type không?

Không cần đọc Secret hoặc cấp cluster-admin để nhận ra API metrics thiếu. Nhờ platform owner kiểm tra nếu thuộc phạm vi control plane.

### 9.5. Pod `Ready` và `Available` khác nhau

Deployment `readyReplicas` đếm Pods Ready theo semantics của Pod, còn `availableReplicas` liên quan `minReadySeconds` của Deployment nếu cấu hình. Một Pod vừa Ready có thể chưa được coi Available ngay trong workload status.

HPA `currentReplicas` là một khái niệm khác. Vì thế khi đo hiệu quả scale nên ghi **thời điểm Pod Ready, Available và request thật bắt đầu được đáp ứng** thay vì chỉ xem HPA update.

### 9.6. Metrics/alerts nên gắn với SLO

Một bộ quan sát hữu ích:

- HPA current/desired replicas theo thời gian.
- HPA ở trần `maxReplicas` trong thời gian kéo dài.
- `ScalingActive`/`AbleToScale`/`ScalingLimited` conditions bất thường.
- CPU utilization thực và CPU throttling, memory working set.
- Pod Pending, readiness transition, scheduling latency, image pull latency.
- Deployment desired/ready/available replicas.
- HTTP request rate, p95/p99 latency, error rate, saturation, queue depth.
- Node allocatable/capacity, Pending Pods và node autoscaling activities.

Metrics từ kube-state-metrics/controller/Prometheus có thể hữu ích nhưng **tên và labels cần đối chiếu đúng phiên bản exporter**. Tránh giả định một metric hoặc recording rule có mặt ở mọi cluster.

## 10. Lab: min=2, max=5, HPA CPU 60% và tải ngắn hạn có giới hạn

### 10.1. Mục tiêu lab

Lab tạo một HTTP server Python tối giản:

- `GET /healthz`: phản hồi nhanh để readiness probe không bị nhầm với tải.
- `GET /`: trả thông báo bình thường.
- `GET /burn`: thực hiện một vòng tính toán CPU **có giới hạn thời lượng** trước khi trả response.
- Một Deployment ban đầu có 2 Pods và một ClusterIP Service.
- Một HPA CPU với `minReplicas=2`, `maxReplicas=5`, target utilization 60%.
- Một Pod phát tải **chạy giới hạn tối đa 180 giây**, không có public ingress.

Mục tiêu **không phải tạo benchmark, DDoS hay kiểm thử mức chịu tải production**. Tất cả workload trong namespace riêng, CPU limits nhỏ, không cần privileged/hostNetwork, không sửa flags của kube-controller-manager hay cài metrics-server. Không thực thi lab nếu cluster không thuộc phạm vi bạn được phép sử dụng.

### 10.2. Điều kiện tiên quyết

1. Cluster thực hành được phê duyệt và namespace riêng `hpa-limits-lab`.
2. Metrics API/resource metrics **đang hoạt động**; nếu không, làm phần phân tích, **không tự cài metrics-server**.
3. Quyền tạo Deployment, Service, HPA, Pod trong namespace lab và quyền xem metrics/events cần thiết.
4. Image `python:3.12-alpine` và `busybox:1.36` được registry/admission cho phép.
5. Có CPU/RAM capacity cho tối đa 5 server Pods, mỗi Pod request `50m CPU`, limit `200m CPU`, và Pod phát tải limit `100m CPU`.
6. Không có HPA khác cùng target, không có GitOps tự ghi đè `spec.replicas`.
7. Không cấp LoadBalancer/Ingress/public endpoint; Pod loadgen gửi nội bộ qua ClusterIP.

**Nếu bất kỳ điều kiện nào chưa đủ, dừng trước `kubectl apply`.** Có thể đọc manifest, tính ma trận scaling và chạy lệnh chỉ đọc trên ứng dụng thử đã có.

### 10.3. Preflight

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace hpa-limits-lab
kubectl top nodes

kubectl auth can-i create deployments -n hpa-limits-lab
kubectl auth can-i create services -n hpa-limits-lab
kubectl auth can-i create horizontalpodautoscalers -n hpa-limits-lab
kubectl auth can-i create pods -n hpa-limits-lab
~~~

Namespace có thể trả NotFound nếu chưa tạo; kiểm tra `auth can-i` theo scope chưa tồn tại không thay việc xác nhận quota/admission. Nếu thiếu quyền xem node/metrics, nhờ owner cung cấp kết quả cần thiết, không tự nâng quyền.

Nếu được phép và namespace chưa tồn tại:

~~~bash
kubectl create namespace hpa-limits-lab
kubectl -n hpa-limits-lab get deployments,services,hpa,pods
~~~

**Không dùng namespace đã có người khác sở hữu** hoặc trùng tên resources. Nếu cần tên khác, thay nhất quán toàn bộ manifest và commands.

### 10.4. Manifest Deployment và Service (không mở Internet)

Lưu thành `hpa-base.yaml`. Python server chỉ phản hồi text giả, không lưu state hoặc truy cập dữ liệu thật.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cpu-demo
  namespace: hpa-limits-lab
  labels:
    app: cpu-demo
spec:
  replicas: 2
  revisionHistoryLimit: 2
  selector:
    matchLabels:
      app: cpu-demo
  template:
    metadata:
      labels:
        app: cpu-demo
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 15
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: http
          image: python:3.12-alpine
          imagePullPolicy: IfNotPresent
          command: ["python3", "-u", "-c"]
          args:
            - |
              from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
              import time

              class Handler(BaseHTTPRequestHandler):
                  def do_GET(self):
                      if self.path.startswith("/burn"):
                          deadline = time.perf_counter() + 0.06
                          result = 0
                          while time.perf_counter() < deadline:
                              result = (result * 1664525 + 1013904223) & 0xffffffff
                          body = b"work-complete\n"
                      elif self.path == "/healthz":
                          body = b"ok\n"
                      else:
                          body = b"cpu-demo\n"
                      self.send_response(200)
                      self.send_header("Content-Type", "text/plain")
                      self.send_header("Content-Length", str(len(body)))
                      self.end_headers()
                      self.wfile.write(body)

                  def log_message(self, format, *args):
                      pass

              ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
          env:
            - name: PYTHONDONTWRITEBYTECODE
              value: "1"
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 50m
              memory: 48Mi
            limits:
              cpu: 200m
              memory: 128Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: v1
kind: Service
metadata:
  name: cpu-demo
  namespace: hpa-limits-lab
  labels:
    app: cpu-demo
spec:
  type: ClusterIP
  selector:
    app: cpu-demo
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

**Vì sao đặt CPU requests=50m và CPU limits=200m?** HPA sử dụng utilization tương đối với **request**; giới hạn này giữ chi phí CPU tối đa của demo nhỏ trên mỗi Pod. Target 60% tương ứng khoảng `30m` CPU bình quân mỗi Pod. Tải CPU có chủ đích ở `/burn` có thể khiến HPA tăng replicas nếu Metrics API hoạt động.

**Quan trọng:** Python `ThreadingHTTPServer` minh họa CPU-bound workload có GIL; throughput/latency không đại diện ứng dụng production. Các câu lệnh tạo Pod/code này chỉ dành cho lab đã được phê duyệt; không dùng để benchmark cluster.

### 10.5. Manifest HPA v2

Lưu thành `hpa-cpu.yaml`:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: cpu-demo-hpa
  namespace: hpa-limits-lab
  labels:
    app: cpu-demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: cpu-demo
  minReplicas: 2
  maxReplicas: 5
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
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 120
      selectPolicy: Max
      policies:
        - type: Pods
          value: 1
          periodSeconds: 60
~~~

Trong lab:

- **Min=2:** giữ ít nhất 2 desired replicas.
- **Max=5:** không để HPA yêu cầu vượt 5; không phải trần số Pod của rolling update.
- **Target CPU 60%:** metric HPA tính dựa request 50m, không dựa CPU limit 200m.
- **Scale-up:** ổn định 0 giây và policies cho tăng dần tối đa theo phép chọn `Max`.
- **Scale-down:** xem lịch sử recommendation 120 giây và giới hạn giảm khoảng 1 Pod/60s, để dễ quan sát scale-down **có chủ đích chậm**.

Các thời gian cấu hình không tạo cam kết chính xác về số giây Pod Ready. Metrics/controller/scheduler vẫn có thể mất nhiều thời gian hơn.

### 10.6. Áp dụng Deployment và Service trước HPA

Chỉ trong cluster và namespace lab được cho phép:

~~~bash
kubectl config current-context
kubectl -n hpa-limits-lab get deployment,service,hpa,pods

kubectl apply -f hpa-base.yaml
kubectl -n hpa-limits-lab rollout status deployment/cpu-demo --timeout=180s
kubectl -n hpa-limits-lab get pods -l app=cpu-demo -o wide
kubectl -n hpa-limits-lab get service cpu-demo

kubectl apply -f hpa-cpu.yaml
kubectl -n hpa-limits-lab describe hpa cpu-demo-hpa
kubectl -n hpa-limits-lab get hpa cpu-demo-hpa
~~~

**Không phát tải nếu Deployment chưa có Pod Ready hoặc Metrics API chưa cung cấp CPU metrics**. Kiểm tra:

~~~bash
kubectl -n hpa-limits-lab top pods
kubectl -n hpa-limits-lab get hpa cpu-demo-hpa -o yaml
kubectl -n hpa-limits-lab get events --sort-by=.metadata.creationTimestamp
~~~

Kỳ vọng ban đầu:

~~~text
HPA MINPODS = 2
HPA MAXPODS = 5
HPA REPLICAS ≈ 2, nếu metric hợp lệ và chưa cần scale
Deployment AVAILABLE = 2, nếu Pod Ready/Available
~~~

`kubectl get hpa` có thể báo `<unknown>` tại TARGETS khi metrics chưa đủ; chưa chắc là lỗi vĩnh viễn. Nếu kéo dài, kiểm tra Metrics API, CPU requests và HPA Conditions.

### 10.7. Thử HTTP nội bộ không tạo public ingress

Có thể port-forward Service để chứng minh app phục vụ HTTP mà không tạo external LoadBalancer:

~~~bash
# Chạy ở terminal riêng, chỉ Service trong namespace lab.
kubectl -n hpa-limits-lab port-forward service/cpu-demo 18080:80
~~~

Từ terminal khác:

~~~bash
curl -i http://127.0.0.1:18080/healthz
curl -i http://127.0.0.1:18080/
~~~

**Không dùng port-forward làm nguồn stress test HPA**: port-forward có tuyến mạng khác traffic nội bộ qua Service và không đại diện load balancer production.

### 10.8. Pod phát tải có thời hạn

Lưu thành `hpa-loadgen.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: cpu-demo-loadgen
  namespace: hpa-limits-lab
  labels:
    app: cpu-demo-loadgen
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 180
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 5
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: loadgen
      image: busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Bounded, in-cluster HPA lab traffic"
          for i in 1 2 3; do
            (
              while true; do
                wget -q -T 3 -O /dev/null \
                  http://cpu-demo:80/burn || true
              done
            ) &
          done
          wait
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Tải chỉ gửi từ **một Pod với tối đa ba vòng request tuần tự song song**, đến Service nội bộ `http://cpu-demo:80/burn`. Pod có deadline khoảng **180 giây**. Loadgen CPU limit 100m, server CPU limit 200m/Pod, HPA tối đa 5 desired Pods. Những giới hạn này **không bảo đảm không ảnh hưởng node nhỏ**, nên chỉ chạy ở cluster được phép và có capacity phù hợp.

**Không đổi `cpu-demo` thành hostname, IP hay API endpoint ngoài lab.** Không tăng concurrency/thời lượng trên cluster chia sẻ. Nếu NetworkPolicy chặn loadgen, điều tra rule namespace theo chính sách, không gỡ network controls tùy tiện.

### 10.9. Quan sát scale-up

Mở một terminal theo dõi HPA:

~~~bash
kubectl -n hpa-limits-lab get hpa cpu-demo-hpa -w
~~~

Terminal khác:

~~~bash
kubectl -n hpa-limits-lab get pods -l app=cpu-demo -w
~~~

`-w` chạy cho đến khi dừng Ctrl+C. Khi baseline và Metrics API đã sẵn sàng:

~~~bash
kubectl -n hpa-limits-lab get hpa cpu-demo-hpa
kubectl apply -f hpa-loadgen.yaml
kubectl -n hpa-limits-lab get pod cpu-demo-loadgen
kubectl -n hpa-limits-lab get hpa cpu-demo-hpa
kubectl -n hpa-limits-lab top pods
~~~

Ghi bảng quan sát:

| Giai đoạn | CPU target/current | HPA desired | Deployment desired/available | Pod Ready/Pending |
| --- | --- | --- | --- | --- |
| Trước tải | Target 60%, current có thể thấp | Thường 2 | 2/2 nếu khỏe | 2 Ready |
| Sau tải | Current có thể trên 60% | Có thể 3–5 | Có thể lệch | Pod mới khởi tạo |
| Tải cao kéo dài | Current có thể vẫn cao | Tối đa 5 | Có thể thiếu Available | Xem Events |
| Sau loadgen dừng | CPU hạ dần | Có thể giữ cao | Có thể còn 3–5 | HPA stabilization |
| Ổn định lâu hơn | CPU thấp | Có thể về 2 | 2/2 nếu khỏe | 2 Ready |

**Đây là kỳ vọng, không phải test phải pass trong 180 giây**. Với metrics lag, image pull, node nhỏ hoặc network policy, kết quả có thể khác. Ghi sự thật, không sửa control plane để ép kết quả.

### 10.10. Kiểm chứng nguồn gốc scale

~~~bash
kubectl -n hpa-limits-lab describe hpa cpu-demo-hpa
kubectl -n hpa-limits-lab get hpa cpu-demo-hpa -o yaml
kubectl -n hpa-limits-lab top pods --containers
kubectl -n hpa-limits-lab get deployment cpu-demo -o wide
kubectl -n hpa-limits-lab get pods -l app=cpu-demo -o wide
kubectl -n hpa-limits-lab get events --sort-by=.metadata.creationTimestamp
~~~

Cần đọc:

1. **Metric hợp lệ không?** `currentMetrics`/`TARGETS`, `ScalingActive`.
2. **Desired thay đổi không?** `status.desiredReplicas`, `lastScaleTime`.
3. **Deployment có nhận spec không?** `spec.replicas` và controller Events.
4. **Pods sẵn sàng khi nào?** Conditions, Events, startup, readiness, EndpointSlice.

Metric vượt 60% nhưng HPA chưa scale có thể do metric chưa đủ, tolerance, startup handling, controller chưa reconcile, error hoặc behavior. **Không kết luận từ một snapshot**.

### 10.11. Tải dừng nhưng chưa scale-down

`activeDeadlineSeconds: 180` khiến loadgen dừng, có thể vào trạng thái `Failed` với reason `DeadlineExceeded`. **Đó là kết thúc theo giới hạn thời gian có chủ đích**, không nhất thiết lỗi.

~~~bash
kubectl -n hpa-limits-lab get pod cpu-demo-loadgen
kubectl -n hpa-limits-lab describe pod cpu-demo-loadgen
kubectl -n hpa-limits-lab get hpa cpu-demo-hpa
kubectl -n hpa-limits-lab top pods
~~~

Vì sao downscale chưa ngay:

- Samples CPU có thể vẫn cao trong cửa sổ đo trước.
- HPA có `scaleDown.stabilizationWindowSeconds: 120`.
- Rate policy cho giảm khoảng tối đa 1 Pod/60 giây.
- Nếu mất metrics, controller có thể ngần ngại downscale.
- Độ trễ controller reconciliation và Pod termination còn tiếp diễn.

**Không xóa Pod server thủ công chỉ vì HPA chưa giảm về 2.** Phân biệt giữ ổn định có chủ đích với lỗi metrics.

### 10.12. Tự phân tích các timestamp

Từ các snapshots ghi lại, trả lời:

1. Loadgen bắt đầu khi nào và CPU metric vượt 60% lúc nào?
2. HPA desiredReplicas đổi sau metric bao lâu?
3. Pod mới được tạo/schedule khi nào?
4. Pod mới Ready sau khi tạo bao lâu?
5. HPA có chạm max=5 không và ứng dụng phản hồi thế nào?
6. Tải ngừng lúc nào, vì sao downscale không diễn ra ngay?
7. Có thể đo p95 latency thực chỉ từ `kubectl get hpa` không?

**Không thể chứng minh SLO chỉ từ HPA status**. Cần request metrics/tracing và các timestamp cập nhật endpoints để định lượng.

### 10.13. Dọn lab an toàn

~~~bash
kubectl config current-context
kubectl -n hpa-limits-lab get pods,deployments,services,hpa

# Gỡ Pod phát tải trước.
kubectl delete -f hpa-loadgen.yaml --ignore-not-found

# Gỡ HPA để nó ngừng điều chỉnh replicas.
kubectl delete -f hpa-cpu.yaml --ignore-not-found

# Gỡ Deployment/Service của lab.
kubectl delete -f hpa-base.yaml --ignore-not-found

kubectl -n hpa-limits-lab get pods,deployments,services,hpa
~~~

Chỉ xóa namespace `hpa-limits-lab` nếu chính bạn tạo riêng và đã kiểm kê không có tài nguyên của người khác. **Không sửa/xóa metrics-server, HPA controller, Node Autoscaler, ClusterRole hoặc tài nguyên cluster dùng chung** để làm lab.

### 10.14. Nếu không có Metrics API: bài tập tính toán thay thế

Không cần apply:

~~~text
Target CPU = 60%
minReplicas = 2
maxReplicas = 5
Current replicas = 2
Current CPU = 120% of request

Raw recommendation = ceil(2 * 120 / 60) = 4
Bounded recommendation = 4
~~~

Sau đó giả sử `currentReplicas=4`, CPU=180%:

~~~text
Raw recommendation = ceil(4 * 180 / 60) = 12
Bounded recommendation = 5
~~~

Các phép tính giả định tolerance/missing metrics/rate limits không đổi kết quả. **Bài toán giấy không chứng minh HPA đã hoạt động trong cluster thực**.

## 11. Runbook: HPA không scale, scale chậm hoặc scale nhưng không có capacity

### 11.1. Sơ đồ chẩn đoán đầu-cuối

~~~mermaid
flowchart TD
    A["Ứng dụng quá tải / HPA không phản hồi"] --> B{"HPA có metric hợp lệ?"}
    B -->|Không| C["Metrics API, adapter, requests, RBAC, conditions"]
    B -->|Có| D{"Recommendation vượt tolerance & min/max?"}
    D -->|Không| E["Target, metric ratio, tolerance, max/min"]
    D -->|Có| F{"Behavior cho phép scale ngay?"}
    F -->|Không| G["Stabilization window và scaling policies"]
    F -->|Có| H{"HPA desired có đổi?"}
    H -->|Không| I["Scale target, AbleToScale, API/RBAC conflict"]
    H -->|Có| J{"Deployment tạo đủ Pods?"}
    J -->|Không| K["Quota, rollout controller, admission, HPA/GitOps conflicts"]
    J -->|Có| L{"Pods Scheduled & Ready?"}
    L -->|Không| M["FailedScheduling, node autoscaling, image, probes, PVC"]
    L -->|Có| N{"Request latency và throughput cải thiện?"}
    N -->|Không| O["Service routing, saturation, CPU throttle, DB/network/queue"]
    N -->|Có| P["Đo time-to-capacity và SLO sau scale"]
~~~

### 11.2. Bước 1 — HPA có trỏ đúng scale target?

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get hpa TEN_HPA -o yaml
kubectl -n TEN_NAMESPACE describe hpa TEN_HPA
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT
~~~

Kiểm tra `spec.scaleTargetRef`:

- `apiVersion`/`kind`/`name` đúng Deployment/StatefulSet hỗ trợ Scale không?
- HPA và target ở **cùng namespace**?
- Target có vừa đổi tên/được recreate trong rollout không?
- Có HPA khác cùng quản target hoặc Helm/GitOps viết `spec.replicas` liên tục không?
- `AbleToScale` condition có ghi lỗi đọc/ghi Scale subresource không?

**Không tự sửa ClusterRole/controller RBAC** khi phát hiện `Forbidden` trong cluster production; phải chuyển đúng platform owner.

### 11.3. Bước 2 — CPU requests và metric hợp lệ?

~~~bash
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o yaml
kubectl -n TEN_NAMESPACE top pods
kubectl -n TEN_NAMESPACE top pod TEN_POD --containers
kubectl -n TEN_NAMESPACE describe hpa TEN_HPA
~~~

Tìm:

- Container nào không có `resources.requests.cpu`?
- HPA target metric là `Utilization` hay `AverageValue`?
- CPU hiện tại được tính theo request nào?
- Có sidecar dùng CPU làm lệch metric ứng dụng không?
- Metrics API có trả dữ liệu Pod vừa tạo không?
- CPU startup làm Pod chưa Ready và khiến thuật toán thận trọng không?
- Có NodeLocal/metrics-server/adapter outage khiến current metrics `unknown` không?

**Nếu CPU requests=10m quá nhỏ**, HPA 60% có nghĩa target chỉ 6m CPU; rất dễ lên max dù app chưa đạt throughput mong đợi. Ngược lại requests quá lớn có thể khiến CPU utilization thấp dù request queue tăng.

### 11.4. Bước 3 — Cận min/max có đang giới hạn?

~~~bash
kubectl -n TEN_NAMESPACE get hpa TEN_HPA \
  -o custom-columns=MIN:.spec.minReplicas,MAX:.spec.maxReplicas,CURRENT:.status.currentReplicas,DESIRED:.status.desiredReplicas
kubectl -n TEN_NAMESPACE describe hpa TEN_HPA
~~~

Nếu desired=max và CPU vẫn vượt target, có thể chạm **ceiling**; điều kiện `ScalingLimited` và Events giúp xác nhận. Không mặc định tăng max ngay, vì node capacity và downstream dependencies có thể là giới hạn cứng.

Nếu desired=min dù CPU rất thấp, đây có thể là **floor đúng cấu hình**. Không kỳ vọng HPA giảm dưới min chỉ vì tải tạm về 0.

### 11.5. Bước 4 — Tại sao không thay đổi dù công thức nhẩm khác?

Kiểm tra:

1. `ratio` đã vượt tolerance thực tế chưa?
2. Metric sample mới hay có độ trễ/caching?
3. Có missing metrics hoặc Pods chưa Ready không?
4. Có nhiều metrics, metric nào đề xuất replicas cao hơn?
5. Có scaleDown stabilization window còn giữ recommendation cũ không?
6. Các `policies`/`selectPolicy` có giới hạn thay đổi trong period không?
7. Có lỗi controller khi cập nhật Scale target không?

**Ví dụ:** current=5, CPU=62%, target=60%, raw ceil trả 6. Nhưng ratio `62/60≈1,033` có thể nằm trong tolerance 10%, nên không tăng. Chưa chắc bất kỳ thành phần nào bị lỗi.

### 11.6. Bước 5 — Desired tăng nhưng Pod Pending

~~~bash
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o wide
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
kubectl -n TEN_NAMESPACE describe pod TEN_PENDING_POD
~~~

Các nguyên nhân:

- Node không đủ CPU/memory allocatable theo requests, dù CPU thực còn nhàn.
- Namespace `ResourceQuota` hoặc `LimitRange`.
- Pod nodeSelector/required nodeAffinity/topologySpread/anti-affinity không thể thỏa.
- Taints/tolerations sai.
- PVC Pending, PV node affinity/Multi-Attach nếu workload stateful.
- Image pull secret, Pod Security admission hoặc registry error.
- Node autoscaling chưa provision node mới hoặc đã chạm node pool max/cloud quota.

**Đừng giảm requests quá mức để ép schedule**: metrics HPA có thể bị méo, Pod có thể OOM/CPU throttling, tăng latency. Tối ưu dựa load test, không chỉnh mù.

### 11.7. Bước 6 — Pods Running nhưng chưa Ready

Đọc Pod status và Events:

~~~bash
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE logs TEN_POD --all-containers=true --tail=100
~~~

Không gửi logs có API tokens/PII ra ngoài. Kiểm tra:

- Startup/readiness probes có đúng endpoint và thời gian khởi tạo?
- Dependency như DB/Redis/queue có kết nối được?
- Init container/migration có đang chờ không?
- Có CPU throttling trong startup không?
- Certificate, Secret, ConfigMap, CSI volume mount có lỗi không?
- Readiness báo OK có thật app nhận request được hay chỉ health-check trống?

Nếu HPA tạo 8 Pods nhưng chỉ 3 Ready, **tăng max từ 8 lên 12** thường chưa giải quyết nguyên nhân Pod không Ready.

### 11.8. Bước 7 — Pods Ready nhưng SLO vẫn xấu

HPA scale đúng có thể **không giải quyết**:

- App I/O-bound: CPU thấp nhưng DB/network latency cao.
- DB max connections hoặc lock contention.
- Gateway/Ingress rate limiting, queue, load balancer/session stickiness.
- Shared storage throughput, PVC/RWX lock contention.
- GC pauses, CPU limits throttling, memory pressure.
- Service EndpointSlice chưa có endpoint mới hoặc load distribution không đều.
- Traffic burst ngắn đến trước autoscale và đã gây queue backlog.

Quan sát p95/p99, queue depth, downstream latency, DB connections và error rate. HPA `currentReplicas` tăng là **tín hiệu hành động**, không phải bằng chứng tải đã phục hồi.

### 11.9. Bước 8 — HPA không scale down

Nếu workload vẫn cao replicas sau khi traffic giảm:

- `minReplicas` có phải đang là floor?
- Metrics CPU/memory đã thực sự giảm chưa?
- Metrics có đầy đủ không; missing metrics có đang làm controller thận trọng?
- Có metric thứ hai (queue depth/memory) vẫn yêu cầu nhiều replicas không?
- `scaleDown.stabilizationWindowSeconds` là bao lâu?
- `policies` cho phép giảm tối đa bao nhiêu Pods trên mỗi period?
- Pod termination/draining có kéo dài, khiến spec/actual khác không?
- GitOps/manual scale/HPA khác có tranh quyền không?

**Đừng xóa Pod cưỡng bức** để hạ cost khi workload còn active requests hoặc stateful transactions.

### 11.10. Bảng đối chiếu triệu chứng

| Triệu chứng | Khả năng thường gặp | Bằng chứng |
| --- | --- | --- |
| HPA `TARGETS=<unknown>` | Metrics API thiếu dữ liệu, CPU requests không phù hợp | `describe hpa`, metrics-server/adapter health |
| HPA `ScalingActive=False` | Metric target không tính được | Conditions/message |
| HPA `AbleToScale=False` | Không đọc/ghi Scale target | Target tồn tại, API/RBAC, Events |
| HPA desired luôn = min | Metric thấp hoặc chưa có tín hiệu hợp lệ | Min, current metrics, tolerance |
| HPA desired = max, latency tăng | Trần HPA hoặc downstream bottleneck | `ScalingLimited`, app latency, queue, DB |
| HPA desired tăng, Pod Pending | Thiếu node/quota/topology/storage | Scheduler Events |
| Pod Running, Ready thấp | Probes, app startup/dependencies | Pod conditions, logs |
| Pod Ready nhiều hơn nhưng 5xx tăng | Backend chưa warm-up hoặc dependency nghẽn | Request logs, downstream metrics |
| HPA scale lên/xuống liên tục | Metric noise, threshold quá sát, stability quá nhỏ | HPA history, metric plots, behavior |
| CPU utilization >100% | CPU usage lớn hơn requests | Requests/limits, CPU throttling |
| Không scale từ 0 | HPA CPU không có signal scale-from-zero hoặc unsupported config | Min/feature/scaler design |
| Scale-down rất chậm | Stabilization/rate limit/cpu memory chưa giảm | HPA behavior, history, metrics |
| Deployment replicas bị kéo qua lại | GitOps/manual scale/HPA conflict | Managed fields, operator/git state |
| HPA nhiều metrics scale xuống không được | Một metric lỗi hoặc metric khác đòi nhiều Pod | `describe hpa`, adapters |
| Tải có spike nhanh hơn HPA | Metrics sampling + Pod cold-start | End-to-end timeline |

### 11.11. Runbook không nên bắt đầu bằng thay flags cluster

Các flags như `--horizontal-pod-autoscaler-sync-period`, `--horizontal-pod-autoscaler-cpu-initialization-period` hoặc default stabilization là **cấu hình control plane dùng chung**. Chỉnh toàn cluster có thể tác động mọi HPA, metric pipeline và API load.

Trình tự an toàn hơn:

1. Lấy bằng chứng HPA/Deployment/Pod/metric thật.
2. Sửa requests, probes, workload metric hoặc HPA `behavior` của **một ứng dụng thuộc quyền sở hữu** nếu cần.
3. Test trong staging với traffic được kiểm soát.
4. Nếu vẫn cần thay controller global flags, giao platform team đánh giá tác động nhiều namespace/HPA, change window và rollback.

Không tự chạy CLI vào control-plane node để chỉnh sync period cho một bài lab.

## 12. HPA trong production: lựa chọn metric, cost và guardrails

### 12.1. CPU không phải metric phù hợp cho mọi hệ thống

Với CPU-bound compute API, CPU utilization thường hữu ích. Với I/O-bound server, queue consumer hoặc web app chờ database, CPU có thể thấp ngay khi request latency cao. HPA dựa CPU sẽ **không phản ứng đúng** với sự cố khác CPU.

| Workload | Metric có thể hữu ích | Cảnh báo |
| --- | --- | --- |
| CPU-bound HTTP service | CPU utilization, CPU throttling | Requests phải hợp lý |
| Queue workers | Queue depth/age, lag, throughput | Metric adapter/event scaler phải đáng tin |
| API concurrency-limited | Inflight requests/connections | Cần đo per replica và cân bằng traffic |
| Memory-bound service | Memory working set/utilization | Memory thường không giảm nhanh sau tải |
| Batch processing | Work items queued, age, worker capacity | Không scale vượt external rate limits |
| Web API chờ DB | Latency/queue/DB saturation | Thêm Pods có thể làm DB nặng hơn |

HPA có thể dùng **Resource**, **ContainerResource**, **Pods**, **Object** hoặc **External** metrics trong `autoscaling/v2` tùy hỗ trợ. Các metric ngoài CPU/memory cần custom/external metrics API adapter; không phải chỉ viết tên metric mới là cluster tự có dữ liệu.

### 12.2. RPS trung bình không nói hết burstiness

Giả sử trung bình 100 RPS/phút nhưng mỗi 10 giây đầu có 500 RPS rồi rơi về gần 0. HPA đọc CPU average/metric windows có thể không tăng kịp lúc burst. Cần xem:

- Burst peak và thời lượng, không chỉ minute average.
- Queueing buffer và backpressure.
- Replicas nền đủ đáp ứng phần tail.
- Autoscaler dựa metric gần nhu cầu thực và có đủ throughput metrics.
- Khả năng route/load balance sau khi Pod mới Ready.

**MinReplicas và startup optimization thường là lớp phòng thủ đầu tiên cho spike ngắn**, trong khi HPA hữu ích với tải tăng kéo dài.

### 12.3. Dùng cận trên theo downstream capacity

Nếu mỗi Pod mở 20 DB connections và DB giới hạn 200 connections tổng, `maxReplicas=20` có thể gây tối đa 400 connections từ ứng dụng (chưa tính sidecars/jobs), **vượt DB capacity**. Cần:

- Giới hạn connection pool theo replicas.
- Dùng proxy/pooler khi phù hợp.
- Chọn maxReplicas theo workload capacity tests, DB pool và external API budgets.
- Áp rate limiting/backpressure cho request vượt khả năng.
- Quan sát saturation của downstream trước khi tăng max.

HPA không phải lớp chống quá tải toàn bộ hệ thống khi dependency yếu nhất không scale.

### 12.4. MinReplicas cho availability và locality

Đặt min=3 nhưng scheduler đặt cả ba Pod trên cùng node có thể không đạt mục tiêu chịu node failure. Dùng:

- Pod topology spread constraints giữa nodes/zones phù hợp.
- Pod anti-affinity hoặc scheduling policies theo availability goals.
- PodDisruptionBudget để hạn chế voluntary disruption.
- Readiness/liveness/startup probes đúng mục tiêu.
- Đủ node capacity, requests/quota, fault tolerance của database/cache.

**Min replicas là một input của HA design**, không phải substitute cho topology.

### 12.5. Autoscaling và stateful workloads

Một StatefulSet có thể được HPA scale nếu metric/scale target phù hợp, nhưng tăng replicas không tự mở rộng throughput của database stateful. Cần xem:

- Mỗi replica có PVC riêng hay cùng PVC?
- StorageClass/CSI có provision thêm volume kịp không?
- Replica mới cần bootstrap/restore/replication catch-up bao lâu?
- Scale-down có làm mất quorum/leader hay mất dữ liệu?
- Membership reconfiguration theo ứng dụng có an toàn không?

**Không scale database cluster bằng CPU HPA mặc định** nếu application không có cơ chế membership/retention/leader/quorum đúng. HPA không thay database operator.

### 12.6. HPA, GitOps và spec.replicas ownership

Một tình huống GitOps phổ biến:

~~~text
Git manifest Deployment.spec.replicas = 2
HPA scale Deployment lên 6
GitOps sync đưa replicas về 2
HPA lần sau nâng trở lại 6
→ churn, request errors, confusion
~~~

Thiết kế quyền sở hữu:

- HPA sở hữu số replicas động qua Scale.
- Manifest Deployment xác định Pod template/strategy/resources; tránh công cụ deploy liên tục ép replicas cố định.
- Nếu công cụ GitOps hỗ trợ ignore differences/field management, cấu hình đúng cho `spec.replicas` với policy ownership.
- Khi thay min/max/target, version HPA YAML qua PR và có review/rollback.
- Đảm bảo không có hai HPA cùng target.

Không phải mọi công cụ GitOps tự động xung đột: hành vi phụ thuộc cách quản field, server-side apply và cấu hình diff/sync. **Quan sát trạng thái thực** trước khi suy luận.

### 12.7. Cluster Autoscaler tương tác với HPA

~~~text
CPU ↑ → HPA desired ↑ → Pod Pending vì thiếu CPU
       → node autoscaler có thể mở node pool
       → Pod được schedule → start/Ready
~~~

Nếu không có node autoscaler, HPA vẫn tăng desired và Pods Pending. Nếu có:

- Phải có node pool/instance type phù hợp Pod requests.
- Cloud quota/node pool max/cost limit có thể chặn.
- Taints/affinity/PVC topology có thể ngăn Pods dùng node mới.
- DaemonSets/CNI/CSI khởi động cùng node tiêu thụ tài nguyên.
- Node scale-down có ổn định riêng, khác HPA scale-down.

Thêm node không giải quyết app startup dài hay database saturation. Cần capacity headroom phù hợp SLO nếu response time của node provisioner chậm.

### 12.8. Đặt SLO về autoscaling phù hợp

Một SLO nội bộ có thể là:

> Sau khi sustained load vượt ngưỡng trong ít nhất N giây, trong điều kiện Metrics API/node capacity khỏe, ứng dụng đạt X% target Available replicas và p95 latency dưới Y ms trong Z giây.

Những giá trị N/X/Y/Z **phải do nhóm xác định từ dữ liệu load test**; Kubernetes không có SLO chung áp cho mọi app. Ghi thêm:

- Điều kiện baseline và traffic pattern.
- HPA current/desired timeline.
- Thời điểm tạo/schedule/Ready/Available Pod mới.
- Node provisioning delay và resource metrics latency.
- Error budget và downstream health.

Một số hệ thống chọn **pre-scaling theo lịch** trước campaign/flash sale để tránh phải đợi metric CPU tăng.

## 13. Case study: HPA tăng replicas nhưng trang checkout vẫn timeout

### 13.1. Bối cảnh

Ứng dụng checkout ban đầu chạy hai Pod. Các container có:

~~~yaml
resources:
  requests:
    cpu: 150m
    memory: 128Mi
  limits:
    cpu: "1"
    memory: 512Mi
~~~

HPA:

~~~yaml
minReplicas: 2
maxReplicas: 6
metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 65
~~~

Trong chiến dịch khuyến mãi, traffic tăng khoảng năm lần. Trước spike, CPU trung bình khoảng 30% requests.

### 13.2. Timeline giả định

| Mốc | Quan sát | Điều cần hiểu |
| --- | --- | --- |
| T0 | Traffic tăng mạnh | App chưa có thêm capacity |
| T+10s | CPU hai Pod cao, p95 tăng | Pod cũ đang nghẽn |
| T+25s | Metrics phản ánh CPU ~160% requests | Tín hiệu scale đã có |
| T+40s | HPA desired từ 2 lên 5 | HPA đã hành động, nhưng chưa có 5 Pod Ready |
| T+45s | ReplicaSet tạo Pod, hai Pod Pending | Node hiện tại thiếu capacity |
| T+70s | Node provisioner yêu cầu node mới | Hạ tầng bắt đầu mở rộng |
| T+110s | Pod mới được schedule | Image pull/startup bắt đầu |
| T+150s | Một số Pod mới Ready | Capacity mới xuất hiện một phần |
| T+170s | HPA desired đạt 6 (max) | HPA chạm cận trên |
| T+200s | p95 vẫn cao, DB connections quá tải | Downstream bottleneck |

Các số trên **chỉ để minh họa phương pháp suy luận**, không phải default timeline của Kubernetes.

### 13.3. Chẩn đoán chưa đủ

Đề xuất “tăng `maxReplicas` từ 6 lên 30 là xong” bỏ qua:

- HPA đã scale desired ở T+40, nhưng phải chờ node/scheduler/startup thêm hơn 100s.
- Thêm Pod có thể tăng queue của scheduler và chi phí node.
- Database đang quá tải, số Pods lớn hơn có thể tạo thêm connections và retry storms.
- Readiness dễ dãi khiến Pod chưa warm-up nhận traffic và tăng 5xx.

### 13.4. Phân tách các nguyên nhân

~~~text
T0 spike
  │
  ├─ Metric sampling: tới khoảng T+25
  ├─ HPA reconcile / Scale: tới khoảng T+40
  ├─ Scheduler / node capacity: tới khoảng T+110
  ├─ App startup / readiness: tới khoảng T+150
  └─ DB saturation: vẫn tồn tại sau khi thêm Pods
~~~

Không thể sửa năm vấn đề bằng một trường HPA.

### 13.5. Kế hoạch cải thiện

**Ứng phó burst:**

- Giữ `minReplicas` hợp lý từ peak load test; pre-scale trước campaign nếu biết lịch.
- Queue/backpressure/rate limits để tránh dồn hết request vào DB.
- Theo dõi p95/p99 và error budget trong giai đoạn thiếu capacity.

**HPA và metrics:**

- Xem latency của Metrics API và CPU requests; xác minh không có missing metrics.
- Dùng `behavior.scaleUp` hợp lý, không vô tình giới hạn quá chậm.
- Với workload I/O-bound, xem custom metric concurrency/queue nếu adapter có hỗ trợ.

**Hạ tầng:**

- Dành headroom node hoặc tối ưu node autoscaler/provisioner theo SLO.
- Tối ưu image size, startup, readiness, warm-up và dependency connection.
- Tránh affinity/topology không thể thỏa trong cluster thực.

**Downstream:**

- Giới hạn connection pool theo mỗi replica, dùng pooler nếu phù hợp.
- Profile DB queries/locks, điều chỉnh concurrency.
- Thêm cache/batching phù hợp với consistency.
- Có circuit breaker để ngăn lỗi lan rộng.

### 13.6. Chọn max dựa bằng chứng

Giả sử load test cho biết:

~~~text
Một Pod xử lý ổn định khoảng 80 RPS trong workload mẫu
DB chịu khoảng 500 RPS trước khi latency tăng mạnh
Mục tiêu sử dụng không quá 80% DB capacity khi bình thường
~~~

Không thể đơn giản lấy `maxReplicas = ceil(500/80)` rồi coi xong. Cần xét phân bố request, CPU limits/throttling, DB connection pool, concurrency, zone/node failure, traffic burstiness và tốc độ Pod Ready.

**Replica giới hạn phải đến từ capacity test theo SLO và dependency**, không chỉ từ phép chia average RPS.

### 13.7. Điều kiện xác nhận sau khắc phục

Đợt test lại cần có:

- Timestamp spike, metric phản ánh và HPA desired thay đổi.
- Pod được tạo, schedule, Ready và nhận traffic.
- HPA có chạm min/max không, lý do.
- Pending Pods/DB saturation còn không.
- p95/p99, 5xx, retry rate, throughput và queue age.
- Scale-down ổn định, không flapping và có cost chấp nhận được.

**Chỉ tăng replicas thành công không đủ coi autoscaling đã phục hồi SLO.**

## 14. Những ngộ nhận cần tránh

**"minReplicas=3 đảm bảo ba Pod luôn Ready."** Sai. Min là cận dưới HPA desired, không đảm bảo scheduling/readiness.

**"maxReplicas=10 nghĩa Kubernetes luôn cấp được 10 Pods."** Sai. Node, quota, storage và admission còn giới hạn.

**"maxReplicas=10 nghĩa số Pod objects tuyệt đối không vượt 10."** Sai. Deployment RollingUpdate có thể có `maxSurge`.

**"Chu kỳ HPA 15s nghĩa spike phục hồi sau 15s."** Sai. Metrics lag, scheduling, startup và endpoint propagation còn mất thời gian.

**"HPA trực tiếp tạo Pod và cấp node."** Sai. HPA cập nhật Scale; Deployment/ReplicaSet và Node Autoscaler là tầng khác.

**"CPU target 60% là 60% CPU limit hoặc toàn node."** Sai. CPU utilization HPA dựa trên CPU requests.

**"CPU utilization không thể >100%."** Sai. CPU usage có thể lớn hơn request khi còn capacity và limit cho phép.

**"Phép ceil cho 6 thì HPA luôn scale thành 6."** Sai. Tolerance, missing metrics và behavior có thể thay quyết định.

**"Metrics API không có thì CPU HPA vẫn scale bình thường."** Sai. Cần metric hợp lệ.

**"Metric mới cập nhật thì Pod mới Ready ngay."** Sai. Scale decision và capacity readiness là hai thời điểm riêng.

**"StabilizationWindowSeconds là delay chính xác cho mọi lần scale."** Sai. Nó dùng lịch sử recommendations, không phải timer đơn giản.

**"periodSeconds=60 nghĩa HPA chỉ chạy mỗi phút."** Sai. Nó giới hạn rate scaling trong cửa sổ, khác sync period.

**"selectPolicy Max luôn tốt vì nhanh hơn."** Sai. Có thể gây cost và downstream overload.

**"HPA không scale down chắc chắn bị lỗi."** Sai. Có thể đang ở min/stabilization, metric thiếu hoặc metric thứ hai vẫn cao.

**"Hai metrics được lấy trung bình số replicas."** Sai. Thông thường chọn recommendation cao nhất.

**"Deployment Available=3 khi HPA desired=8 nghĩa HPA tính sai."** Sai. Pod creation/scheduling/startup có thể không theo kịp.

**"Scale replicas làm throughput tăng tuyến tính."** Sai. CPU throttling, DB locks, shared storage và network có thể nghẽn.

**"CPU HPA tự scale từ 0 chỉ nhờ HTTP request."** Sai trong mô hình thông dụng; cần scaler/signal scale-from-zero được hỗ trợ.

**"GitOps và HPA cùng ép replicas không cần phân quyền."** Sai. Conflict có thể tạo liên tục scale up/down.

**"Tăng max=100 luôn bảo vệ spikes."** Sai. Có thể tăng cost/quota/DB connection overload.

**"Pod Ready thì traffic cân bằng đều tức thì."** Sai. Endpoint propagation, keep-alive, gateway và sticky sessions còn ảnh hưởng.

**"Chỉ xem kubectl get hpa là đủ đo time-to-capacity."** Sai. Cần metric, Scale, Pod scheduling, readiness và request outcome.

## 15. Bài tập tự kiểm tra có đáp án gợi ý

### Bài tập 1 — minReplicas và Ready

HPA có `minReplicas: 3`. Deployment báo 3 desired nhưng chỉ 1 Available. Kubernetes có vi phạm minReplicas không?

**Gợi ý đáp án:** Không nhất thiết. Min=3 ràng buộc **đích HPA**, không bảo đảm 3 Pods Ready/Available. Kiểm tra Pod status, scheduler, readiness, container startup, node capacity.

### Bài tập 2 — maxReplicas cắt đề xuất

HPA đang có 4 replicas, CPU trung bình 150% requests, target=60%, min=2, max=6. Tính raw recommendation và bounded result.

**Gợi ý đáp án:** `ceil(4×150/60)=10`; sau cận max là **6**. Trong thực tế tolerance/behavior/metric completeness vẫn ảnh hưởng.

### Bài tập 3 — minReplicas cắt giảm

HPA có 6 replicas, CPU=10%, target=60%, min=2, max=10. Giới hạn nhỏ nhất HPA có thể yêu cầu là bao nhiêu?

**Gợi ý đáp án:** Raw `ceil(6×10/60)=1`; cận min=2 nên **không thấp hơn 2**. Stabilization/rate limit có thể khiến nó giữ 6 hoặc giảm từng bước.

### Bài tập 4 — CPU requests và utilization

Container request `cpu: 100m`, limit `cpu: 400m`, thực dùng trung bình `250m`. HPA CPU Utilization là khoảng bao nhiêu?

**Gợi ý đáp án:** `250/100×100%=250%`, không phải 62,5% của CPU limit. Giá trị vượt 100% là hợp lệ khi usage vượt request.

### Bài tập 5 — Target và CPU limit

HPA target CPU 60%, container request 50m và limit 200m. Usage nào tương ứng 60% request?

**Gợi ý đáp án:** Khoảng **30m CPU**, không phải 120m. Đây là lý do requests phải được lựa chọn từ capacity profiling.

### Bài tập 6 — Tolerance

Hiện có 5 replicas, CPU=61%, target=60%. Phép ceil sơ bộ cho 6. Với tolerance khoảng 10%, HPA thường đổi thành 6 không?

**Gợi ý đáp án:** Thường **không**, vì ratio `61/60≈1,017` lệch quá nhỏ. Tolerance thực phụ thuộc cấu hình/phiên bản.

### Bài tập 7 — Ratio giảm nhẹ

HPA CPU=58%, target=60%, hiện 4 replicas. Có nên mặc định scale xuống 3 chỉ vì metric thấp hơn target?

**Gợi ý đáp án:** Không. Chênh ~3,3% thường nằm trong tolerance; stabilization và scaling policies cũng có thể giữ số replicas.

### Bài tập 8 — Nhiều metrics

HPA CPU đề xuất 4, memory đề xuất 7, custom metric đề xuất 5 replicas. Nếu cả ba metrics hợp lệ, đề xuất sơ bộ là bao nhiêu?

**Gợi ý đáp án:** **7** vì HPA thường lấy recommendation lớn nhất rồi xét min/max và behavior, không lấy trung bình 5,33.

### Bài tập 9 — Một metric bị lỗi

CPU metric đề xuất scale-down từ 6 xuống 3, custom metric bị lỗi. HPA có chắc scale xuống 3 không?

**Gợi ý đáp án:** Không. HPA có cơ chế thận trọng khi một metric không lấy được, đặc biệt không scale-down nếu metric lỗi có thể yêu cầu nhiều Pods hơn. Xem `describe hpa`/conditions.

### Bài tập 10 — HPA sync không phải SLO

Cluster có HPA sync period 15s, Pod mới mất 45s từ tạo đến Ready. Có thể cam kết spike được hấp thụ sau 15s không?

**Gợi ý đáp án:** Không. Metrics sampling, phase của controller, Scale update, scheduling, startup, readiness, endpoints và capacity còn tạo trễ.

### Bài tập 11 — Metric sampling lệch pha

Metrics scrape mỗi khoảng 15s và HPA reconcile cũng khoảng 15s. Spike xảy ra ngay sau một scrape. Có thể HPA lần kế tiếp vẫn dùng metric cũ không?

**Gợi ý đáp án:** Có thể, vì hai lịch không đồng bộ và metrics có caching/window. Không lấy `15+15=30` như một guarantee cứng.

### Bài tập 12 — periodSeconds và sync period

Policy `type: Pods, value: 1, periodSeconds: 60` có nghĩa HPA chỉ chạy một lần mỗi 60s không?

**Gợi ý đáp án:** Không. Đây là **rate policy** giới hạn mức thay đổi replicas trong period, khác tần suất reconcile HPA.

### Bài tập 13 — selectPolicy Max

HPA hiện 4 replicas. ScaleUp có `Pods: 2/60s` và `Percent: 100/60s`, `selectPolicy: Max`. Chính sách nào cho mức tăng tối đa cao hơn?

**Gợi ý đáp án:** `Percent 100%` cho phép tối đa khoảng 4 Pods tăng trong period từ 4 replicas, lớn hơn Pods=2. Nhưng cận max, stabilization và các lần scale trước vẫn có thể giới hạn kết quả thực.

### Bài tập 14 — selectPolicy Min

Với cùng hai chính sách ở bài 13 nhưng `selectPolicy: Min`, mức tăng theo policy chặt hơn là bao nhiêu?

**Gợi ý đáp án:** `Pods=2` trong khoảng 60s là chính sách hạn chế hơn tại 4 replicas; không có nghĩa HPA sẽ tự tăng đủ 2.

### Bài tập 15 — Scale-down stabilization

CPU vừa giảm, raw recommendation từ 8 xuống 3, scaleDown stabilization 300s. Có thể mong giảm ngay xuống 3 không?

**Gợi ý đáp án:** Không. Lịch sử recommendation cao hơn có thể giữ số Pods trong cửa sổ. Sau đó còn rate limits và metric updates.

### Bài tập 16 — ScaleDown policies

ScaleDown chỉ cho giảm 1 Pod/60s, HPA hiện 6 replicas và metric muốn 2. Có thể giảm thẳng 6→2 trong một vòng không?

**Gợi ý đáp án:** Theo chính sách này, **không** nếu đang được thực thi; cần giảm qua các bước theo giới hạn rate, ngoài ổn định và reconcile.

### Bài tập 17 — Chạm max

`maxReplicas=5`, HPA desired=5, CPU target 60%, CPU thực liên tục 180%. Vấn đề nào phải xem trước khi tăng max?

**Gợi ý đáp án:** Node/quota capacity, CPU throttling, request latency, DB/queue/shared storage bottleneck, cost và `ScalingLimited`. Nếu downstream nghẽn, thêm Pods còn có thể xấu hơn.

### Bài tập 18 — HPA desired khác Available

HPA desired=8, Deployment spec=8 nhưng Available=3 và có 5 Pods Pending. HPA đã “không thực hiện scale” chưa?

**Gợi ý đáp án:** HPA có thể đã cập nhật Scale đúng. Bước thiếu nằm ở scheduling/creation/readiness; xem Pending Events, quota, nodes, affinity, PVC và node autoscaling.

### Bài tập 19 — Surge khi update

HPA `maxReplicas=8`. Trong RollingUpdate, Deployment có `maxSurge: 25%`. Có thể thấy hơn 8 Pod objects tạm thời không?

**Gợi ý đáp án:** Có thể, vì surge thuộc Deployment rollout; HPA max ràng buộc desired target, không phải trần tuyệt đối của mọi Pod object tạm.

### Bài tập 20 — CPU startup và readiness

Một JVM mới khởi động dùng CPU rất cao trong 90s nhưng chưa Ready. Có nên xem mọi CPU đó là lưu lượng production tăng?

**Gợi ý đáp án:** Không. HPA có xử lý readiness/startup CPU theo cửa sổ cấu hình; thiết kế startupProbe/readiness đúng và quan sát metric theo tuổi Pod, tránh startup storm.

### Bài tập 21 — Memory không giảm

Traffic hạ, CPU thấp nhưng memory working set vẫn cao và HPA dùng cả CPU/memory. HPA có thể giữ nhiều replicas không?

**Gợi ý đáp án:** Có. Memory metric có thể vẫn đòi nhiều Pods; multi-metric HPA chọn recommendation lớn nhất. Cần hiểu heap/cache và metric policy.

### Bài tập 22 — Metrics API unavailable

`kubectl top pods` báo Metrics API not available và HPA `TARGETS=<unknown>`. Thay `maxReplicas: 5` thành 20 có sửa vấn đề không?

**Gợi ý đáp án:** Không. Phải xử lý Metrics API/metrics-server/adapter, permissions, kubelet scrape và CPU requests theo quyền quản trị.

### Bài tập 23 — Thiếu CPU requests ở sidecar

Deployment có app container request CPU đầy đủ, nhưng sidecar thiếu `requests.cpu`. HPA CPU Utilization hoạt động bất thường. Cần xem gì?

**Gợi ý đáp án:** Kiểm tra requests của các container trong Pod và metric/cách tính theo HPA Resource CPU; không chỉ nhìn container app. Sửa rendered deployment manifests và tránh requests quá thấp.

### Bài tập 24 — Node autoscaler không có

HPA tăng từ 2 lên 6, các Pod mới Pending vì thiếu node, cluster không có node autoscaler. Có nên rút ngắn HPA sync 15s→5s không?

**Gợi ý đáp án:** Không giải quyết thiếu node. Cần capacity plan, node provisioning hợp lệ, quota/node pool và scheduling; HPA sync nhanh hơn chỉ có thể tạo requests mới sớm hơn.

### Bài tập 25 — GitOps xung đột

GitOps áp `Deployment.spec.replicas=2` mỗi lần sync, HPA muốn 6. Dấu hiệu nào xảy ra?

**Gợi ý đáp án:** Replicas/Pods có thể bị kéo xuống và tăng trở lại, tạo churn. Cần quản lý ownership `spec.replicas`, không để hai controller liên tục ghi mâu thuẫn.

### Bài tập 26 — Scale to zero

HPA CPU thông thường có min=0, không Pod nào đang chạy. Traffic HTTP vào Service có chắc làm HPA scale lên không?

**Gợi ý đáp án:** Không. CPU metric từ Pod không tồn tại không cho signal khởi động; phải có support scale-from-zero/event metric/scaler phù hợp theo cluster.

### Bài tập 27 — Chọn metric cho queue consumer

Worker xử lý message chủ yếu chờ I/O, CPU=20% nhưng queue age tăng. Có nên chỉ dùng CPU HPA target 60%?

**Gợi ý đáp án:** Có thể không phù hợp. Queue depth/age hoặc concurrency thông qua adapter/event-based scaler có thể tốt hơn; vẫn phải ràng buộc max theo downstream throughput.

### Bài tập 28 — Tải spike ngắn

Traffic tăng đột ngột 5s rồi hạ. HPA không scale. Có thể xem đó là bug chắc chắn không?

**Gợi ý đáp án:** Không. Burst có thể kết thúc trước khi metric/HPA thấy tín hiệu đủ bền. Cần minReplicas headroom, queue, rate limits hoặc pre-scaling nếu SLO đòi hỏi.

### Bài tập 29 — Pod Ready không có nghĩa throughput tăng

Deployment từ 2 lên 5 Pods và tất cả Ready, nhưng p95 latency tệ hơn. Hãy nêu ba nguyên nhân.

**Gợi ý đáp án:** DB connection pool/locks bão hòa, CPU throttling, sticky sessions/endpoint imbalance, cache cold start, network/storage I/O hoặc gateway bottleneck. Phải đo SLO và dependency, không chỉ đếm Pod.

### Bài tập 30 — Tính toàn tuyến độ trễ

Spike ở T0; metrics phản ánh T+17s, HPA desired đổi T+32s, Pod được tạo T+34s, schedule T+45s, Ready T+78s và request thật đi vào Pod mới T+82s. Có thể báo “autoscaling hoàn tất sau 32s” không?

**Gợi ý đáp án:** Có thể nói **Scale decision latency** khoảng 32s, nhưng **time-to-useful-capacity** là khoảng **82s** trong ví dụ. Chỉ số cần chọn theo mục tiêu SLO.

### Bài tập 31 — Số Pods vẫn cao khi hết tải

Loadgen dừng ở phút 3, HPA vẫn giữ 5 replicas đến phút 5 rồi xuống 4. Có thể hợp lý không?

**Gợi ý đáp án:** Có thể do metrics window, scaleDown stabilization và rate policy. Cần xem HPA behavior, actual currentMetrics, scale events; không xóa Pods cưỡng bức.

### Bài tập 32 — Ngưỡng min/max và cost

Đội vận hành đặt min=1 để tiết kiệm, nhưng cold startup mất 90s và một Pod chỉ chịu được 50 RPS; peak thường 200 RPS trong 20s. Điều chỉnh nào nên ưu tiên đánh giá?

**Gợi ý đáp án:** Đánh giá tăng minReplica/headroom, pre-scale theo sự kiện, queue/backpressure, tối ưu startup và capacity test. Chỉ đổi HPA sync không đủ để phản hồi burst 20s.

### Bài tập 33 — Chỉ số HPA không phải SLO

Một dashboard báo HPA desired=current=8, `ScalingActive=True`, `ScalingLimited=False`. Có thể kết luận tỷ lệ HTTP 5xx bằng 0 không?

**Gợi ý đáp án:** Không. Các trạng thái chỉ phản ánh autoscaler, không đo correctness/latency/DB/backend errors. Cần request metrics, tracing và app health.

### Bài tập 34 — Node autoscaling và max replicas

HPA có max=12, node pool tối đa thêm hai nodes, Pod requests không vừa với node shape. Scale có thể thành công chỉ bằng tăng HPA max thành 20 không?

**Gợi ý đáp án:** Không. Phải sửa capacity/node shape/taints/affinity/requests hoặc kiến trúc để Pods schedule. Max cao hơn không tự làm node phù hợp xuất hiện.

### Bài tập 35 — Chủ sở hữu flags controller

Bạn muốn giảm `--horizontal-pod-autoscaler-sync-period` từ 15s xuống 5s chỉ cho một ứng dụng. Có nên sửa flags kube-controller-manager production?

**Gợi ý đáp án:** Không như bước đầu. Đây là cấu hình control plane dùng chung. Trước hết xác định bottleneck metrics/startup/scheduler, chỉnh HPA behavior/app trong scope quyền; nếu cần thay global phải qua platform review/change process.

## 16. Checklist trước khi đưa HPA vào production

### 16.1. Chọn metric và scale target

- [ ] Target Deployment/StatefulSet đúng tên, namespace, hỗ trợ Scale subresource.
- [ ] Chỉ có **một HPA** sở hữu target, không có controller khác liên tục ép replicas.
- [ ] Metrics API/adapter hoạt động và có quyền/capacity phù hợp.
- [ ] CPU/memory/custom metric tương quan đủ tốt với app throughput/latency.
- [ ] CPU utilization dựa trên **requests phù hợp**; sidecars không thiếu CPU request.
- [ ] Biết metric window, sample age và missing metrics behavior.
- [ ] Có kiểm thử khi app startup CPU cao nhưng chưa Ready.
- [ ] Không dùng CPU để suy ra trực tiếp hàng đợi hoặc DB latency với workload I/O-bound.
- [ ] Nếu dùng nhiều metrics, hiểu recommendation lớn nhất và lỗi metric khi scale-down.

### 16.2. Đặt minReplicas và maxReplicas

- [ ] `minReplicas` xuất phát từ baseline load, spike duration, cold-start time và availability SLO.
- [ ] `minReplicas` không được hiểu là số Pod luôn Ready/Available.
- [ ] Có topology spread/anti-affinity, capacity và PodDisruptionBudget khi HA yêu cầu.
- [ ] `maxReplicas` dựa capacity test, quota/budget và sức chịu tải downstream.
- [ ] `maxReplicas` không vượt khả năng node pool/StorageClass/DB connections một cách vô trách nhiệm.
- [ ] Có ngưỡng cảnh báo HPA liên tục chạm max kèm saturation/latency.
- [ ] Biết `maxSurge` trong rolling update có thể làm số Pod objects tạm vượt HPA desired.
- [ ] Nếu muốn scale-to-zero, có cơ chế được hỗ trợ thay vì chỉ đặt min=0.

### 16.3. Chọn `behavior` và độ trễ kỳ vọng

- [ ] Phân biệt HPA sync period với metrics sampling, rate policy period và startup time.
- [ ] `scaleUp` nhanh vừa đủ cho SLO nhưng không gây overload DB/API.
- [ ] `scaleDown.stabilizationWindowSeconds` chống flapping/churn phù hợp traffic.
- [ ] `selectPolicy`/`policies` được hiểu đúng: Max/Min là chọn rate policy, không phải cận max/min.
- [ ] Đã đo HPA time-to-decision và Pod time-to-Ready riêng.
- [ ] Đã đo request thực tới endpoints mới, không chỉ HPA desiredReplicas.
- [ ] Có cơ chế pre-scale/queue/backpressure cho spike ngắn hơn vòng phản hồi.
- [ ] Không đổi kube-controller-manager global flags khi chưa có platform review.

### 16.4. Xác minh scheduling và application readiness

- [ ] Deployment container CPU/memory requests có cơ sở load test.
- [ ] Node pool đủ chỗ hoặc node autoscaler/provisioner đã được đánh giá latency.
- [ ] Không có node affinity/taints/topology constraints không thể thỏa khi scale lớn.
- [ ] Image pull, init containers, CSI mounts và secrets đã được kiểm tra.
- [ ] `startupProbe`, `readinessProbe` và graceful termination theo lifecycle thật.
- [ ] Service/EndpointSlice/Ingress routing phân phối traffic tới Pods mới sau Ready.
- [ ] App không mở quá nhiều DB connections, cache/storage/network không thành bottleneck.
- [ ] Khi stateful, scale-down giữ quorum và bảo vệ PVC/data.

### 16.5. Quan sát và rollback

- [ ] Monitor `HPA.status.currentReplicas`, `desiredReplicas`, `currentMetrics` và conditions.
- [ ] Monitor Deployment `spec.replicas`, `readyReplicas`, `availableReplicas`.
- [ ] Monitor Pod Pending, restart, startup/readiness latency và node capacity.
- [ ] Monitor p95/p99 latency, 4xx/5xx, retry, queue age, DB saturation.
- [ ] Có dashboard/alert khi Metrics API lỗi hoặc HPA không thể Scale target.
- [ ] Số liệu so sánh trước/sau thay đổi HPA gồm cả performance và cost.
- [ ] Có PR/owner/rollback cho HPA thresholds và behavior.
- [ ] Không để GitOps và HPA tranh quyền replicas.
- [ ] Không log metric payload hoặc app request có PII/token ra công khai.

## 17. Bảng tóm tắt: hiểu đúng từng giới hạn thời gian và số lượng

| Thuộc tính/khái niệm | Tác dụng | Điều **không** được suy ra |
| --- | --- | --- |
| `minReplicas` | Cận dưới của HPA desired replicas | Luôn có min Pod Ready |
| `maxReplicas` | Cận trên của HPA desired replicas | Node luôn đủ hoặc không có surge Pods |
| `currentReplicas` | Số replicas HPA báo từ target | Số Pod thật sự Available |
| `desiredReplicas` | Đích của HPA sau tính toán/behavior | Throughput đã tăng |
| `target.averageUtilization` | Target CPU/memory theo requests phù hợp | % CPU limit/node |
| **Tolerance** | Tránh scale do tỉ số metric lệch nhỏ | HPA tính đúng phép ceil rồi luôn thực hiện |
| **HPA sync period** | Chu kỳ controller reconcile | Thời gian tối đa từ spike đến Ready |
| **Metrics sampling/window** | Độ mới và granularity tín hiệu | Metric tức thì phản ánh từng request |
| **Scaling policies** | Giới hạn tốc độ thay đổi replica | Chỉ số lần controller chạy |
| **Stabilization window** | Chọn đề xuất từ lịch sử để tránh flapping | Delay cố định bằng đúng số giây |
| **Startup/readiness** | Khi Pod thật sự có thể nhận workload | Pod Running tức là ứng dụng đã phục vụ được |
| **Node autoscaling** | Cấp capacity cho Pod Pending khi có điều kiện | HPA đã yêu cầu là node chắc chắn có ngay |
| **Endpoint propagation** | Service/gateway nhận thông tin backend mới | Connection cũ tự phân phối lại đồng đều |

### 17.1. Công thức và điều kiện cần nhớ

Với một metric hợp lệ, recommendation sơ bộ:

\[
r_{\text{raw}}=
\left\lceil r_{\text{current}}\cdot
\frac{m_{\text{current}}}{m_{\text{target}}}\right\rceil.
\]

Sau đó HPA còn phải xét:

~~~text
Input metrics hợp lệ?
     ↓
Tỉ lệ metric có vượt tolerance?
     ↓
Missing/unready Pods có làm thay hướng tính?
     ↓
Nếu nhiều metrics: recommendation cao nhất và lỗi metric?
     ↓
Cận minReplicas/maxReplicas
     ↓
Stabilization recommendations / scaling rate policies
     ↓
Scale target cập nhật được?
     ↓
Deployment tạo Pod, Scheduler đặt node, Kubelet startup
     ↓
Pod Ready và EndpointSlice/Service cập nhật
     ↓
Request throughput/latency thực cải thiện?
~~~

**Không dùng một phép chia làm bằng chứng HPA thực sẽ thay đổi replicas ngay.**

### 17.2. Phương pháp đo time-to-capacity

Lập sổ thời gian cho mỗi đợt scale:

~~~text
T0       = bắt đầu tải thay đổi
Tmetric  = metric mới thể hiện tải thay đổi
Thpa     = HPA desiredReplicas đổi
Tcreated = Pod mới được tạo
Tsched   = Pod gán node
Tready   = Pod đạt Ready
Tserve   = request thực đến Pod mới, SLO ổn định hơn
~~~

Từ đó tính:

\[
\Delta_{\text{decision}}=T_{\text{hpa}}-T_0,
\quad
\Delta_{\text{usable}}=T_{\text{serve}}-T_0.
\]

Nếu `Δdecision` nhỏ nhưng `Δusable` lớn, tập trung vào scheduling/startup/readiness/endpoint. Nếu `Δdecision` lớn, tập trung vào metric sampling, HPA sync, tolerance, adapter hoặc scale API. Nếu cả hai nhỏ nhưng SLO vẫn xấu, điều tra downstream capacity, workload saturation và traffic distribution.

### 17.3. Kết luận

**`minReplicas` và `maxReplicas` là hai ranh giới cho quyết định số replica HPA mong muốn**, không phải ranh giới cố định cho số Pod Ready, throughput hay chi phí tổng thể. HPA tính nhu cầu từ metric theo công thức tỷ lệ và giới hạn, nhưng tolerance, missing/unready Pods, cửa sổ ổn định và chính sách tăng/giảm làm quá trình thực tế thận trọng hơn phép tính tức thì.

**Chu kỳ HPA chỉ là một đoạn nhỏ của thời gian phản hồi.** Từ traffic spike tới capacity hữu ích còn có metric sampling, reconciles, Scale update, Deployment/ReplicaSet, scheduling, node provisioning, image pull, startup/readiness và routing endpoints. Để vận hành an toàn, hãy chọn min từ **headroom/SLO**, max từ **capacity/cost/downstream**, behavior từ **traffic pattern**, rồi đo **time-to-useful-capacity** và request outcomes thay vì chỉ đếm replicas.

Khi áp dụng Kubernetes theo nguyên tắc trạng thái mong muốn, autoscaling tốt là sự phối hợp giữa HPA, Metrics API, workload controller, scheduler, node autoscaler, networking/Service, storage, RBAC và readiness. Một HPA tăng replicas đúng nhưng ứng dụng vẫn timeout là tín hiệu cần phân tích **toàn chuỗi điều phối** trước khi đổi threshold hoặc scale mạnh hơn. Nhờ hiểu đúng cận min/max, chu kỳ điều khiển và độ trễ phản hồi, bạn có thể thiết kế hệ thống vừa phục hồi tải hiệu quả, vừa tránh quá tải downstream, thao tác thiếu an toàn và chi phí không cần thiết.








