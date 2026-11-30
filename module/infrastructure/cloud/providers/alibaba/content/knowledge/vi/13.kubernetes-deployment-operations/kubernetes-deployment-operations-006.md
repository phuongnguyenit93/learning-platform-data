# HPA và co giãn node pool theo nhu cầu

## 1. Bài toán: ứng dụng tăng tải nhưng cluster không tự có thêm năng lực

Một hệ thống bán hàng trên **Alibaba Cloud** chạy API Spring Boot trong **Container Service for Kubernetes (ACK)**. Bình thường có ba Pod `shop-api` hoạt động ổn định. Vào lúc khuyến mãi, số request tăng gấp sáu: CPU tăng, độ trễ p95 vượt mục tiêu và nhiều request nhận 503. Người vận hành muốn Kubernetes tự tăng số Pod, đồng thời tự bổ sung ECS worker node nếu cluster không còn chỗ đặt Pod mới, rồi thu hẹp hợp lý sau giờ cao điểm.

Có hai vòng co giãn riêng biệt:

- **Horizontal Pod Autoscaler (HPA):** tăng/giảm **replicas** của một workload theo metric như CPU, memory hoặc metric ứng dụng.
- **ACK node scaling:** tăng/giảm **worker nodes** trong những **node pool** đã bật auto scaling khi Pod không thể schedule lên năng lực hiện có hoặc node đủ điều kiện thu hồi.

**Không thể chỉ bật HPA rồi mặc định có thêm ECS.** Nếu thiếu CPU/memory *allocatable*, ENI/Pod IP hoặc node phù hợp, các Pod do HPA tạo thêm có thể mãi **Pending**. Ngược lại, thêm node mới không tự tăng replicas đang có; nếu workload chỉ có ba Pod, ba Pod đó không tự phân bố tải sang node mới.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học triển khai và vận hành ứng dụng từ RAM, VPC, ECS, OSS, database đến container, serverless, sự kiện, giám sát, bảo mật, mở rộng và kiểm soát chi phí. Bài thuộc chương **Triển khai và vận hành Kubernetes**, hướng dẫn phối hợp autoscaling tại tầng ứng dụng với auto scaling tài nguyên ACK.

**Mục tiêu học tập:**

1. Phân biệt HPA, VPA, CronHPA, Cluster Autoscaler và node instant scaling.
2. Giải thích metric pipeline, **resource requests**, công thức HPA, min/max và `behavior`.
3. Tạo Deployment, Service, HPA `autoscaling/v2` và PodDisruptionBudget (PDB) có thể đánh giá bằng `kubectl`.
4. Bật co giãn node pool trong ACK, chọn **node auto scaling** hoặc **node instant scaling (ACK GOATScaler)** phù hợp.
5. Hiểu mối liên hệ **HPA → Pending/Unschedulable Pod → node pool mở rộng → Pod Ready → ALB/Service nhận traffic**.
6. Tính năng lực node từ **allocatable**, DaemonSet overhead, requests, AZ, ENI/Pod IP, quota và giới hạn instance stock.
7. Thiết kế **readiness, graceful termination, PDB, topology spreading, cooldown/stabilization**, tránh dao động và mất request.
8. Chẩn đoán lỗi HPA `unknown`, thiếu metric, Pending do scheduler, scale-out thất bại, scale-in bị chặn và chi phí tăng.

**Phạm vi:** bài tập trung **ACK Managed Cluster** và workload dạng Deployment HTTP. Các giá trị CPU, thời gian, ngưỡng, node count và chi phí đều là **số minh họa**, không phải một lần benchmark hay SLA thực tế. Tính năng phải được xác minh theo phiên bản ACK/Kubernetes, Region và node pool.

## 2. Hai tầng autoscaling phối hợp như thế nào?

~~~mermaid
flowchart TB
    USER["Người dùng tăng request"] --> APP["Service / ALB → shop-api Pods"]
    APP --> MET["Metrics: CPU, memory, RPS, latency"]
    MET --> HPA["HPA controller"]
    HPA --> DEP["Deployment.spec.replicas tăng"]
    DEP --> SCHED["Kubernetes Scheduler"]
    SCHED --> FIT{"Có node đáp ứng requests, affinity, IP?"}
    FIT -->|Có| READY["Pod Scheduled → Ready"]
    FIT -->|Không| PENDING["Pod Pending / Unschedulable"]
    PENDING --> SCALER["ACK node autoscaler hoặc GOATScaler"]
    SCALER --> POOL["Auto node pool + ECS/ESS"]
    POOL --> NEW["Worker Node Ready"]
    NEW --> SCHED
    READY --> APP
    MET -. "Tải giảm" .-> DOWN["HPA giảm replicas"]
    DOWN --> EVICT["Node trống/underutilized, nếu có thể drain"]
    EVICT --> SCALER
~~~

### 2.1. Phân công trách nhiệm

| Thành phần | Điều khiển | Tín hiệu thường dùng | Không tự làm |
| --- | --- | --- | --- |
| **Deployment/ReplicaSet** | Số Pod thực tế theo `replicas` | Giá trị mong muốn trong `spec.replicas` | Không đo workload để quyết định scale |
| **HPA** | Replica count của Deployment/StatefulSet qua `scale` subresource | CPU, memory, custom/external metric | Không tạo ECS worker node |
| **Scheduler** | Gán Pod vào node thích hợp | `requests`, `affinity`, taints, topology, volumes | Không nâng số replicas |
| **ACK node auto scaling / Cluster Autoscaler** | Số worker node trong pool Auto | Pods không schedule được, mức sử dụng tài nguyên **requests** và khả năng drain | Không chọn chỉ vì CPU thực đang 90% |
| **ACK node instant scaling / GOATScaler** | Số worker node trong pool Auto, theo sự kiện | Pods không schedule được, mô phỏng/sẵn hàng tài nguyên | Không cùng chạy với Cluster Autoscaler |
| **ESS (Auto Scaling)** | Hạ tầng ECS theo điều phối của ACK node scaling | Scaling group/configuration do ACK quản lý | Không nên chỉnh tay mà bỏ qua điều khiển ACK |
| **Service/ALB Ingress** | Phân phối request tới Pod Ready | Service endpoints và health | Không bảo đảm RDS còn capacity khi thêm Pod |

**Hiểu đúng điều kiện kích hoạt node scale-out:** node autoscaler theo mô hình Kubernetes thường xem **Pod chưa schedule được do thiếu tài nguyên hoặc ràng buộc node**, rồi mô phỏng xem một node của pool nào có thể chứa Pod đó. Nó **không** chỉ dựa vào ngưỡng CPU sử dụng thực tế của ECS giống các quy tắc scaling truyền thống.

### 2.2. Độ trễ của hai tầng không giống nhau

Một HPA có thể đưa replica count từ 3 lên 6 khá nhanh, nhưng nếu thiếu node thì còn thời gian tạo ECS, boot OS, kubelet join, kéo image, chạy init containers, ứng dụng startup và readiness. Bởi vậy:

~~~text
Thời gian phản ứng end-to-end ≈
    thời gian metric cập nhật / HPA quyết định
  + thời gian scheduler thử đặt Pod
  + thời gian node scaling nếu thiếu capacity
  + thời gian ECS boot, image pull, Pod start
  + readiness / traffic warming
~~~

HPA không phải cơ chế bảo đảm tăng capacity **tức thì**. Workload nhận spike cực ngắn có thể cần baseline replicas, scheduled pre-scaling, queue buffering hoặc cơ chế bảo vệ lưu lượng.

## 3. Các phương án co giãn trong ACK năm 2026

ACK tách **workload scaling** và **compute resource scaling**. Tài liệu Alibaba Cloud cập nhật tháng 9/2026 nêu những lựa chọn sau:

| Nhu cầu | Công cụ | Nhận xét |
| --- | --- | --- |
| Tăng số Pod khi CPU/RPS tăng | **HPA** | Phù hợp online service biến động |
| Tăng Pod trước khung giờ cố định | **CronHPA** | Có thể phối hợp HPA theo cơ chế được ACK hỗ trợ; tránh hai controller giành cùng `replicas` |
| Right-size CPU/memory request | **VPA** | Điều chỉnh requests/limits theo khả năng/khuyến nghị; tránh tranh chấp cùng metric với HPA |
| Thêm ECS khi Pod không schedule được | **Node auto scaling** | Component **`cluster-autoscaler`**, cơ chế đánh giá định kỳ |
| Thêm ECS phản ứng theo sự kiện và quy mô lớn | **Node instant scaling** | Component **`ack-goatscaler`/ACK GOATScaler**, tối ưu cung cấp node theo tín hiệu scheduling |
| Thử tăng node tạm hoặc thay đổi baseline | **Manual node pool scaling** | Không phải tự động theo tải |
| Nhận Pod không cần chờ ECS node | **ECI/virtual node** nếu được hỗ trợ | Lựa chọn khác với ECS node pool, có giới hạn và billing riêng |

**Cập nhật quan trọng:** **node instant scaling không phải chỉ là tên mới của Cluster Autoscaler**. Hai phương án có component, một số giới hạn và cách xử lý scale khác nhau. ACK chỉ cho phép **một** giải pháp node scaling hoạt động trong cùng cluster; không triển khai song song `cluster-autoscaler` và ACK GOATScaler.

Trong ACK, khi tạo/chỉnh node pool **Scaling Mode = Auto**, hệ thống có thể dùng node instant scaling mặc định cho cluster từ Kubernetes 1.24 trở lên theo hướng dẫn console năm 2026; còn cluster cũ có thể dùng node auto scaling. **Hãy đọc Node Scaling Plan thực tế**, không suy ra add-on đang chạy chỉ từ việc node pool có nhãn Auto.

### 3.1. Chọn Cluster Autoscaler hay GOATScaler?

| Tiêu chí | Node auto scaling | Node instant scaling |
| --- | --- | --- |
| Component | `cluster-autoscaler` | ACK GOATScaler |
| Cách hoạt động | Duyệt trạng thái cluster theo chu kỳ | Phản ứng theo sự kiện scheduling và tối ưu provisioning |
| Phạm vi | Pool đã bật Auto | Pool đã bật Auto |
| Trường hợp phù hợp | Cluster nhỏ/vừa, yêu cầu tương thích rộng và không cần tăng cực nhanh | Cluster nhiều pool/node, scale liên tục, cần tối ưu tốc độ/tồn kho |
| Scale-in | Đánh giá tài nguyên có thể giải phóng và an toàn eviction | Đánh giá ngưỡng, delay và khả năng eviction theo cơ chế GOATScaler |
| Giới hạn đặc thù | Một số ràng buộc scheduler/PV/tài nguyên mở rộng | Yêu cầu Kubernetes >=1.24; một số feature/mode và scale-in policy khác |

Các mức tốc độ như “45 giây” trong tài liệu là **số tham chiếu từ thử nghiệm/điều kiện sản phẩm**, không phải thời gian tạo node đo được ở mọi Region, instance family hay workload. Việc có image lớn, ENI/IP thiếu hoặc thiếu ECS stock có thể làm tăng trễ hoặc thất bại.

## 4. HPA là một vòng điều khiển Kubernetes

HPA theo dõi metric của workload hỗ trợ scale, tính **desired replicas** và cập nhật `scale` subresource của Deployment hoặc StatefulSet. Controller Deployment/ReplicaSet thực hiện việc tạo/xóa Pod thực tế.

~~~mermaid
sequenceDiagram
    participant APP as shop-api Pods
    participant MET as metrics-server / metrics adapter
    participant HPA as HPA controller
    participant API as Kubernetes API Server
    participant DEP as Deployment controller
    APP->>MET: Container resource metrics (theo pipeline)
    HPA->>MET: Lấy CPU/memory hoặc custom metric
    MET-->>HPA: Metric samples
    HPA->>HPA: Tính desiredReplicas, áp policy và giới hạn
    HPA->>API: Update scale subresource
    API->>DEP: Replica target thay đổi
    DEP->>APP: Tạo hoặc thu hẹp Pods
~~~

Để HPA hoạt động:

1. Workload là **scalable target** (ví dụ Deployment), có Pod đang chạy và resource requests hợp lệ cho metric loại `Utilization`.
2. **Resource Metrics API** (`metrics.k8s.io`) hoạt động; ACK có thành phần thu thập metrics tương thích (ví dụ `metrics-server` theo cấu hình/phiên bản).
3. Với **custom/external metrics**, cần thêm **metrics adapter** cung cấp đúng Kubernetes Metrics API; ví dụ Prometheus Adapter kết nối Alibaba Cloud Managed Service for Prometheus theo cấu hình.
4. RBAC/controller có quyền đọc metrics và cập nhật scale; **không** tạo thêm HPA thứ hai cho cùng workload.
5. Có cơ sở capacity: Pod `requests`, `maxReplicas`, node pool và giới hạn tài nguyên backend đều được lập kế hoạch.

### 4.1. `requests` khác `limits` như thế nào?

~~~yaml
resources:
  requests:
    cpu: 250m
    memory: 512Mi
  limits:
    cpu: "1"
    memory: 1Gi
~~~

- **CPU request `250m`**: scheduler dùng để dành năng lực khoảng **0,25 vCPU**; HPA CPU `averageUtilization` dùng **mức CPU thực tế / CPU request** làm tỷ lệ.
- **CPU limit `1`**: container không dùng vượt 1 vCPU theo cgroup enforcement; CPU có thể bị throttling. HPA không lấy CPU limit làm mẫu số khi tính `averageUtilization`.
- **Memory request `512Mi`**: scheduler dùng khi xếp Pod; nếu memory limit 1 GiB, vượt giới hạn có thể bị OOMKilled.
- **Không đặt request** cho resource đang dùng metric Utilization khiến HPA không thể tính phần trăm đúng cho những Pod/container liên quan. Nếu Pod có nhiều container, kiểm tra requests ở từng container.
- **Request quá thấp** làm HPA báo utilization cao và scheduler nhét nhiều Pod lên node; **request quá cao** tạo Pending và có thể khiến node autoscaler tăng ECS không cần thiết.

Một Pod có sidecar/service mesh agent phải cộng cả request của các container (và tính init container theo quy tắc Kubernetes), chứ không chỉ request của Spring Boot chính.

## 5. Công thức và ví dụ tính số Pod từ HPA

Ở mức nguyên tắc, Kubernetes tính:

\[
\text{desiredReplicas} =
\left\lceil
\text{currentReplicas}
\times
\frac{\text{currentMetricValue}}{\text{desiredMetricValue}}
\right\rceil
\]

Sau đó áp dụng dung sai (*tolerance*), giới hạn `minReplicas/maxReplicas`, chính sách tốc độ scale, readiness và stabilization. **Đây là công thức khái quát**; controller thực tế còn xử lý metric thiếu, Pod chưa Ready, nhiều metric và giới hạn phiên bản.

**Ví dụ CPU:**

- Workload có **4 replicas**.
- Mỗi Pod request CPU **250m**.
- CPU usage trung bình **180m/Pod**.
- Mức sử dụng hiện tại so với request là \(180/250 = 72\%\).
- HPA target `averageUtilization: 60`.

Khi đó:

\[
\left\lceil 4\times\frac{72}{60}\right\rceil
=\left\lceil 4.8\right\rceil = 5\text{ Pods}.
\]

HPA đề xuất **5 Pod**, nếu không bị hạn chế bởi `behavior`/`maxReplicas` hoặc trạng thái metrics.

| Trường hợp (current replicas = 4) | Utilization thực | Target | Desired theo công thức | Nhận xét |
| --- | ---: | ---: | ---: | --- |
| CPU ổn định | 58% | 60% | 4 | Trong vùng tolerance mặc định, thường giữ nguyên |
| CPU cao | 90% | 60% | 6 | Scale-out nếu không chạm max |
| CPU rất cao | 180% | 60% | 12 | Có thể bị giới hạn max/rate |
| CPU thấp | 24% | 60% | 2 | Scale-in có stabilization window |
| CPU thiếu metrics | `unknown` | 60% | Chưa xác định | Điều tra Metrics API/requests |

**Chú ý HPA không scale theo số request HTTP một cách tự nhiên.** Nếu muốn điều khiển theo **requests/second**, **queue length**, active connections hoặc latency, phải cung cấp metric thích hợp (custom/external) và adapter; một số metric như độ trễ p95 có đặc điểm phi tuyến, cần kiểm chứng khả năng scale thực tế.

### 5.1. Nhiều metric trong một HPA

Ví dụ HPA được cấp cả CPU và memory:

- CPU gợi ý 6 replicas.
- Memory gợi ý 8 replicas.
- HPA chọn **8** (giá trị lớn nhất) nếu cả hai metric hợp lệ.
- Nếu một metric bị lỗi mà metric còn lại đề xuất **scale down**, Kubernetes thường **bỏ qua scale down** để tránh hạ capacity khi thiếu dữ liệu; một số tình huống vẫn có thể scale up.

**Memory không phải metric tốt cho mọi ứng dụng Java.** JVM giữ heap/cache có thể không giảm sử dụng memory khi RPS giảm, dẫn tới HPA không scale-in dù traffic đã thấp. CPU, request rate, queue length và concurrency thường cần được xem xét theo profile ứng dụng.

## 6. HPA `behavior`: tránh tăng giảm giật cục

HPA có thể dao động nếu metric biến động mạnh. Trong `autoscaling/v2`, trường `behavior` cho phép đặt:

- **`scaleUp.stabilizationWindowSeconds`**: khoảng thời gian cân nhắc recommendation trước tăng replica (mặc định thường 0 trong Kubernetes).
- **`scaleDown.stabilizationWindowSeconds`**: giữ một phần lịch sử recommendation để không thu hẹp quá sớm (mặc định thường **300 giây**).
- **`policies`**: hạn tốc độ tăng/giảm bằng số Pod cố định hoặc phần trăm trong chu kỳ.
- **`selectPolicy`**: chọn policy cho phép thay đổi lớn nhất (`Max`), nhỏ nhất (`Min`) hoặc vô hiệu (`Disabled`) tùy tình huống.

Ví dụ (chính sách minh họa cho API HTTP):

~~~yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 0
    selectPolicy: Max
    policies:
      - type: Pods
        value: 3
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

Ở đây, scale-up có thể chọn policy cho phép thay đổi lớn hơn, còn scale-down chọn mức **thận trọng hơn**. Không coi cấu hình này tối ưu cho mọi workload; ứng dụng có request ngắn, cache nặng hoặc queue dài sẽ cần chính sách khác.

### 6.1. Có nên đặt `minReplicas: 1`?

Một Pod có thể đủ cho lab nhưng là **điểm lỗi đơn** đối với dịch vụ production. Đặt `minReplicas` theo SLO, số AZ và khả năng readiness. Ví dụ dịch vụ cần HA hai AZ có thể bắt đầu từ **3 replicas** để duy trì capacity khi bảo trì một Pod; vẫn phải kiểm tra topology và backend HA.

HPA thông thường **không tự scale về 0** bằng CPU utilization trong cấu hình cơ bản. Nếu workload cần scale-to-zero, xem mô hình event-based như KEDA/Knative/serverless theo tính năng được ACK hỗ trợ, chứ không đặt `minReplicas: 0` rồi mặc định HPA CPU hoạt động.

## 7. Deployment mẫu: requests, readiness và termination an toàn

Ví dụ ứng dụng `shop-api` chạy trên ACK với artifact do đội CI/CD đưa lên **Container Registry (ACR)**. Image trong ví dụ là **placeholder**, cần thay bằng image thật có endpoint `/actuator/health/readiness` và `/actuator/health/liveness`.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
  namespace: shop
  labels:
    app: shop-api
spec:
  replicas: 3
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: shop-api
  template:
    metadata:
      labels:
        app: shop-api
    spec:
      terminationGracePeriodSeconds: 45
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: shop-api
      containers:
        - name: shop-api
          image: registry.example.com/shop/shop-api:2026.11.1
          ports:
            - containerPort: 8080
              name: http
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            initialDelaySeconds: 10
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            initialDelaySeconds: 20
            periodSeconds: 10
            timeoutSeconds: 3
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            failureThreshold: 30
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: shop-api
  namespace: shop
spec:
  selector:
    app: shop-api
  type: ClusterIP
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

**Giải thích thiết kế:**

- `requests` là đầu vào của **scheduler** và HPA CPU utilization, không nên để trống.
- `replicas: 3` là **baseline lúc tạo Deployment**; sau khi HPA hoạt động, HPA điều khiển số replicas qua `scale`, nên tránh GitOps liên tục ép `spec.replicas` trở lại 3.
- `readinessProbe` chỉ đưa Pod vào danh sách endpoint có thể phục vụ khi ứng dụng Ready; không dùng liveness để thay readiness.
- `startupProbe` giúp quá trình khởi động Java dài không bị liveness giết quá sớm.
- `maxSurge: 1` có thể tạo Pod bổ sung trong rollout; phải tính thêm node/Pod IP.
- `topologySpreadConstraints` với `ScheduleAnyway` **ưu tiên** trải Pod qua AZ, không bắt buộc đạt ràng buộc cứng. Khi cần HA nghiêm ngặt có thể dùng chính sách khác nhưng phải kiểm tác động tới Pending và autoscaler.
- Termination grace 45 giây chỉ là một giới hạn tổng; app còn phải xử lý **SIGTERM**, dừng nhận request mới và chờ request đang chạy hoàn tất.

Với Spring Boot Actuator, cần bật probes và bảo vệ endpoint theo đúng phiên bản ứng dụng. Ví dụ `application.yml`:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Phải kiểm tra endpoint thực sự trả `200` khi Ready. Đừng đưa thông tin dependency, secret hoặc stacktrace vào public health response.

## 8. HPA YAML `autoscaling/v2` cho Deployment

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: shop-api-hpa
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: shop-api
  minReplicas: 3
  maxReplicas: 15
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
          value: 3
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
        - type: Percent
          value: 25
          periodSeconds: 60
      selectPolicy: Min
~~~

**Không** viết hai HPA điều khiển cùng `shop-api`, vì chúng có thể liên tục ghi đè replica count lẫn nhau. Tương tự, nếu CI/CD/Argo CD liên tục sửa `Deployment.spec.replicas`, có thể xuất hiện cuộc đua với HPA; hãy chọn rõ **source of truth** và cấu hình GitOps tránh đồng bộ giá trị replicas đang do HPA sở hữu.

### 8.1. Kiểm tra trạng thái HPA

~~~bash
kubectl -n shop get hpa
kubectl -n shop describe hpa shop-api-hpa
kubectl -n shop get deploy shop-api -o wide
kubectl -n shop get pods -l app=shop-api -o wide
kubectl -n shop top pods
kubectl -n shop get events --sort-by=.lastTimestamp
~~~

Nếu cột `TARGETS` là `<unknown>/60%`, cần đọc **Conditions/Events** của HPA thay vì liên tục nâng `maxReplicas`. Một số lý do gồm metrics-server lỗi, thiếu CPU request, Pod chưa Ready hoặc metrics API không được đăng ký.

## 9. Custom metrics: không phải lúc nào CPU là tín hiệu tốt nhất

API có thể bị nghẽn vì **database, queue, external API, I/O hoặc giới hạn kết nối** khi CPU chỉ 20%. HPA CPU lúc đó có thể không thêm Pod dù p95 latency đã tệ.

| Workload | Metric có thể cân nhắc | Rủi ro khi chọn sai |
| --- | --- | --- |
| Web/API xử lý CPU-bound | CPU utilization / per-pod RPS | RPS cao nhưng request nhẹ không phản ánh DB bottleneck |
| API có giới hạn concurrency | Active requests/pod hoặc in-flight count | Kết nối giữ lâu không đồng nghĩa CPU cao |
| Worker xử lý hàng đợi | Queue backlog, tuổi message, lag/consumer | Tăng worker quá nhiều có thể làm DB/API ngoài quá tải |
| Java service nhiều cache | CPU/RPS/p95; memory để cảnh báo/rightsizing | Memory không giảm sau tải, HPA không scale-in |
| GPU inference | GPU metric qua adapter được hỗ trợ | Không đo cả GPU memory/queue sẽ chọn sai instance |
| Event-driven, tải bằng 0 phần lớn thời gian | Event/queue-based scaling | CPU HPA không hỗ trợ scale-to-zero như mong đợi |

Khi dùng **Alibaba Cloud Managed Service for Prometheus**, Prometheus Adapter có thể cung cấp `custom.metrics.k8s.io` hoặc `external.metrics.k8s.io` cho HPA, nếu cài đặt và ánh xạ đúng. Dưới đây là **mẫu cấu hình khái niệm** cho Pods metric `http_requests_per_second`; tên metric phải được adapter thật expose:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: shop-api-rps-hpa
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: shop-api
  minReplicas: 3
  maxReplicas: 15
  metrics:
    - type: Pods
      pods:
        metric:
          name: http_requests_per_second
        target:
          type: AverageValue
          averageValue: "100"
~~~

**Mẫu thay thế HPA CPU**, không dùng đồng thời với `shop-api-hpa` ở mục 8. Nếu adapter chưa triển khai, mẫu này sẽ không lấy được metric; các endpoint metrics và tên metric không được tự tạo chỉ bằng HPA YAML.

### 9.1. HPA + CronHPA + VPA

ACK có **CronHPA** để dự báo tải theo thời gian và có thể kết hợp với HPA theo giải pháp sản phẩm. Tuy nhiên không được chạy hai controller độc lập **cùng tranh quyền ghi replicas** mà không dùng cơ chế kết hợp chính thức. Cũng không nên để **VPA tự tăng CPU requests** trong khi HPA **đồng thời dùng chính CPU utilization** để scale, bởi mẫu số của HPA đổi liên tục; nếu dùng VPA, cân nhắc chế độ recommendation-only hoặc các metric độc lập.

## 10. HPA không thay thế capacity của node pool

Giả sử `shop-api` đang có **3 Pods**, mỗi Pod request CPU 500m, memory 1 GiB. HPA muốn **12 Pods** vì CPU utilization cao. Scheduler cố xếp thêm 9 Pod:

~~~mermaid
flowchart TB
    H["HPA: desiredReplicas 3 → 12"] --> D["Deployment tạo thêm 9 Pod"]
    D --> S{"Node đang có đủ allocatable & ràng buộc?"}
    S -->|Đủ| R["Pods Scheduled/Ready"]
    S -->|Thiếu| P["Pod Pending: FailedScheduling"]
    P --> A["ACK node scaling phân tích unschedulable Pods"]
    A --> POOL{"Pool Auto phù hợp + min/max + quota/stock/IP?"}
    POOL -->|Có| N["ESS tạo ECS node, kubelet join"]
    N --> R
    POOL -->|Không| F["Pending kéo dài, cần sửa capacity/scheduling"]
~~~

**Bật node scaling không có nghĩa tăng node mỗi khi HPA tăng Pod.** Nếu scheduler vẫn xếp được Pod lên node hiện có, không cần node mới. Chỉ khi scheduler báo **Unschedulable** do điều kiện mà autoscaler có thể xử lý thì việc mở node mới mới có ý nghĩa.

### 10.1. Khi nào Pending không dẫn tới tạo node?

- Pod chờ PVC hoặc Secret/ConfigMap chưa tồn tại; **node mới không giải quyết**.
- `nodeSelector` chỉ nhận node GPU nhưng pool Auto chỉ chứa CPU node.
- Pod yêu cầu 12 vCPU khi instance type lớn nhất của pool chỉ có 8 vCPU, chưa trừ system reserve.
- Taint/toleration, topology/affinity hoặc PV bị ràng buộc AZ mà node pool không đáp ứng.
- Quota instance, vCPU, ENI/IP/vSwitch, ECS stock hoặc RAM service role không cho tạo node.
- Node pool đã chạm **maximum nodes**.

**Nguyên tắc:** scale Pods theo workload; scale **nodes theo khả năng schedule**. Khi các Pod bị Pending, đọc Events của scheduler trước khi kết luận hết ECS.

## 11. ACK node pool: khai báo mức min/max và nguồn ECS

**Node pool** là nhóm node có cấu hình ECS/OS/container runtime/vSwitch, nhãn/taints và quy tắc vận hành tương tự nhau. Auto scaling chỉ áp dụng cho các pool được bật **Scaling Mode = Auto**. Một pool có thể là baseline để chạy system workloads; pool khác tăng theo nhu cầu ứng dụng hoặc GPU.

| Thuộc tính node pool | Ví dụ lab | Câu hỏi cần trả lời |
| --- | --- | --- |
| Scaling Mode | `Auto` | Cluster-level node scaling component đã bật chưa? |
| Min nodes | `2` | Có đủ baseline phục vụ HA/system Pods không? |
| Max nodes | `8` | Đủ peak workload nhưng chặn chi phí? |
| Instance types | Nhiều lựa chọn tương đương | Nếu một family thiếu stock thì có fallback không? |
| vSwitches/AZ | Hai hoặc ba AZ | IP còn trống theo từng AZ? |
| Image/OS | Hệ điều hành ACK hỗ trợ | Node boot và join nhanh, đủ bản vá? |
| Storage | System/data disk cho node | Dữ liệu tạm có thể bị xóa khi scale-in? |
| Labels | `workload=web`, `pool=general` | Workload nào được schedule? |
| Taints | Chỉ đặt khi có mục tiêu cô lập | Pod có tolerations phù hợp? |
| Billing | Pay-as-you-go cho elastic capacity | Có dùng Spot/ràng buộc gián đoạn không? |
| RAM role/SG | Role và network theo ACK | Có quyền ESS/ECS, NAT/ACR, CNI? |

**Min/Max là của node pool** và có thể có nhiều pool; **Min/Max của HPA là số Pod của workload**. Không lấy `HPA maxReplicas=15` và suy `nodePool.maxNodes=15` nếu một node chứa được nhiều Pod hoặc có DaemonSet overhead.

### 11.1. Hai lựa chọn tự co giãn node trên ACK

1. **Node auto scaling:** chọn **Node Scaling Plan: Auto Scaling**; ACK triển khai/vận hành `cluster-autoscaler` và sử dụng ESS để tạo ECS khi Pods unschedulable.
2. **Node instant scaling:** chọn **Node Scaling Plan: Instant Scaling**; ACK dùng **GOATScaler**, giải quyết nhanh hơn một số trường hợp scale nhiều pool/node và theo dõi tồn kho ECS.

ACK Managed Cluster và ACK Dedicated Cluster có yêu cầu **RAM authorization** khác nhau. Trên console, làm theo precheck và grant service role đúng, không tự cấp `AdministratorAccess` cho toàn đội chỉ để sửa một lỗi scaler.

### 11.2. Không thao tác trực tiếp lên ESS group do ACK quản lý

ACK tích hợp với **Elastic Compute Service (ECS)** và **Auto Scaling (ESS)** để tạo/gỡ worker. Những thay đổi bằng tay trong ESS, ECS, tags hoặc scaling group ngoài luồng có thể tạo **configuration drift** với ACK. Thực hiện scaling qua **ACK Node Pools**, giữ IaC khai báo nhất quán và rà event thay đổi khi cần.

### 11.3. Điều chỉnh node pool có áp dụng ngược không?

Theo tài liệu quản lý node pool, một số thay đổi cấu hình (instance type, system disk, image, vSwitch) chủ yếu ảnh hưởng **node mới được tạo**, không làm toàn bộ node cũ tự thay đổi. Muốn nâng image/OS hoặc đổi cấu hình cho node hiện có, cần cơ chế upgrade/node replacement riêng, có drain, PDB và kiểm soát SLO.

## 12. Cách bật node autoscaling trên ACK Console

Đây là hướng dẫn khái quát trên **ACK Managed Cluster**; tên menu có thể khác theo edition/phiên bản:

1. Vào **ACK → Clusters → chọn cluster → Nodes → Node Pools**.
2. Tại **Node Scaling**, chọn **Enable** hoặc Edit nếu đã bật. Nếu chưa kích hoạt **ESS/Auto Scaling**, hoàn tất precheck/kích hoạt theo yêu cầu.
3. Hoàn tất **RAM service-role authorization** được console yêu cầu.
4. Chọn **Node Scaling Plan = Auto Scaling** (`cluster-autoscaler`) **hoặc** **Instant Scaling** (ACK GOATScaler), không chạy song song.
5. Chọn chính sách scale-in, timeout/trigger delay và các tùy chọn nâng cao theo giải pháp; đọc cảnh báo về mất dữ liệu tại node khi scale-in.
6. Tạo hoặc chỉnh node pool: **Scaling Mode = Auto**, chọn **min/max nodes**, instance types, vSwitches theo AZ, image, disk, SG, labels/taints và billing phù hợp.
7. Đảm bảo một Pending Pod có requests, affinity và volume phù hợp **ít nhất một cấu hình node pool**, và pool chưa max.
8. Kiểm tra add-on `cluster-autoscaler` hoặc `ack-goatscaler` đã hoạt động; thu metrics/logs và test trong sandbox.

**Về billing:** node pool Auto có thể **release ECS pay-as-you-go** khi thu hẹp. Subscription instances có thể chỉ bị rời cluster chứ không hoàn lại/không release theo cơ chế sản phẩm, vì thế không dùng giả định “scale-in = hết mọi phí”. Với node mới, tính cả system/data disk, EIP/NAT, logging, traffic và quota.

## 13. Quy hoạch dung lượng từ `allocatable`, không phải tổng vCPU

Giả sử chọn một ECS worker **4 vCPU/8 GiB RAM**, nhưng kubelet/system daemons và ACK networking đã dự trữ một phần. Để minh họa, node chỉ còn:

~~~text
Node capacity (spec tổng):
  cpu=4000m, memory=8192Mi

Node allocatable (giả định sau reserve):
  cpu=3500m, memory=7168Mi

DaemonSet/system Pods requests (giả định):
  cpu=300m, memory=768Mi

Năng lực còn để schedule application Pods:
  cpu=3200m, memory=6400Mi
~~~

Nếu mỗi Pod `shop-api` request **500m CPU và 1.024Mi memory**, bỏ qua giới hạn Pod IP/ENI và overhead khác, số Pod mỗi node:

\[
\min\left(
\left\lfloor\frac{3200}{500}\right\rfloor,
\left\lfloor\frac{6400}{1024}\right\rfloor
\right)
=\min(6,6)=6\text{ Pod}.
\]

Nếu HPA cần **18 replicas** thì về mặt requests cần **ít nhất 3 node** cỡ đó. Nhưng **3 node không đảm bảo HA** khi một node bị lỗi: cần headroom N+1 hoặc dự phòng AZ, và tính DaemonSet/kubelet, hệ thống, Pod tối đa/node, network và workload khác.

### 13.1. Kịch bản mất AZ

Có 12 Pod phân bố đều trên 2 AZ, mỗi AZ 2 node:

- Nếu AZ-A mất, các Pod AZ-A có thể cần được tái tạo ở AZ-B.
- AZ-B cần **đủ node IP/ENI/Pod IP** và tài nguyên schedulable để chứa replicas thay thế.
- Node pool tối đa 8 node **tổng** không đồng nghĩa AZ-B có thể tăng tới 8 node nếu chỉ có một vSwitch ít IP hoặc ECS stock hạn chế.
- Pod gắn **zonally bound disk PVC** có thể không thể schedule ở AZ khác dù CPU còn thừa.

Nếu SLO yêu cầu không suy giảm khi mất AZ, dự toán capacity của **AZ còn sống ngay trước sự cố**, không chỉ trông đợi autoscaler khởi động ECS sau khi outage xảy ra.

### 13.2. Chi phí và tỷ lệ packing

Với Pods nhỏ, **kube-system/DaemonSet overhead** chiếm tỷ trọng lớn trên node rất nhỏ. Với Pods lớn, số Pod/node thấp và việc scale-in dễ bị ngăn vì chưa có node đủ chỗ nhận Pod di chuyển. Chọn instance family theo benchmark latency, memory, ENI quota và network; không chỉ theo giá vCPU/giờ.

## 14. Scheduling policy ảnh hưởng trực tiếp đến node autoscaling

Node autoscaler chỉ mở được capacity mà scheduler **có thể sử dụng**. Vì thế, `requests`, affinity, taints, zone và volumes là một phần của chiến lược scaling.

| Cơ chế | Tác dụng | Lỗi khi sai |
| --- | --- | --- |
| `nodeSelector` | Chỉ chạy trên node có label tương ứng | Không pool Auto nào có label đó → Pending |
| `nodeAffinity` | Chọn instance/pool/zone phù hợp | Constraint quá chặt làm scaler không tìm được pool |
| `taints/tolerations` | Cô lập GPU/critical/system pool | Pod không toleration, pool tăng cũng không dùng được |
| `topologySpreadConstraints` | Phân tán Pod giữa node/AZ | `DoNotSchedule` cứng có thể tạo Pending khi AZ thiếu stock |
| `podAntiAffinity` | Tránh đồng vị trí replica | Required anti-affinity có thể vượt số node hoặc AZ khả dụng |
| PVC/CSI topology | Đảm bảo volume attach tại AZ/loại disk | Node mới khác AZ không giúp được |
| Priority/Preemption | Ưu tiên workload quan trọng | Có thể đẩy workload khác ra ngoài, gây biến động tải |
| Namespace quota | Giới hạn CPU/memory/Pods namespace | Quota không được gỡ chỉ bằng thêm node |

### 14.1. Trường hợp Pod “quá lớn”

Một Pod request 8 vCPU/32 GiB có thể **không** được xếp lên pool dùng ECS 4 vCPU/8 GiB, ngay cả khi pool maxNodes là 100. Node autoscaler không “gộp” nhiều node để tạo một Pod đủ lớn. Cần chọn **instance family lớn hơn**, giảm requests nếu đang đặt sai hoặc chia workload thành nhiều Pod nhỏ hơn nếu app hỗ trợ.

### 14.2. Không lạm dụng hard topology constraints

Đặt `whenUnsatisfiable: DoNotSchedule` có ích khi bắt buộc phân tán AZ, nhưng cũng làm Pod Pending khi một AZ không thể tạo ECS. Trong môi trường có ràng buộc mạnh, phải chuẩn bị node pool/vSwitch/instance stock đúng AZ và test failover. Với một lab giáo dục, `ScheduleAnyway` giúp minh họa scheduler mà ít nguy cơ deadlock.

## 15. Scale-in an toàn: không chỉ là giảm số Pod và release ECS

Scale-out chủ yếu liên quan thời gian cấp capacity. **Scale-in** có nguy cơ làm mất request, gãy kết nối dài, gián đoạn tác vụ nền hoặc xóa dữ liệu nằm trên local disk. Quy trình cần phối hợp giữa **HPA, Kubernetes eviction, application graceful shutdown và ACK node scaling**.

~~~mermaid
sequenceDiagram
    participant H as HPA
    participant D as Deployment
    participant S as Kubernetes Service / Ingress
    participant P as Pod ứng dụng
    participant N as ACK Node Scaler
    participant E as ECS worker
    H->>D: Giảm desired replicas (sau stabilization)
    D->>P: Pod vào Terminating, phát SIGTERM
    P->>P: Ngừng nhận việc mới, hoàn tất request đang chạy
    S->>S: Endpoint không Ready, dừng gửi request mới khi cập nhật
    D->>P: Hết termination grace thì container bị dừng
    N->>N: Node ít dùng, mô phỏng eviction/rescheduling
    N->>E: Cordon/Drain theo cơ chế ACK
    N->>E: Release node nếu đủ điều kiện
~~~

**Thứ tự thực tế không nhất thiết hoàn toàn như sơ đồ.** ACK scaler và Deployment controller chạy độc lập, Service endpoint thay đổi bất đồng bộ và ứng dụng phải tự xử lý shutdown. `terminationGracePeriodSeconds` không phải bảo đảm toàn bộ request được hoàn tất nếu client/proxy hoặc node có timeout thấp hơn.

### 15.1. Một server cần chuẩn bị gì để scale-in?

1. Bật **readiness endpoint** cho phép rút Pod khỏi load balancing khi đang ngừng phục vụ.
2. Xử lý **SIGTERM**: không nhận job mới, chờ request đang xử lý, đóng connection pool và flush logs theo giới hạn thời gian.
3. Với HTTP keepalive, WebSocket, SSE, gRPC streaming: hỗ trợ **reconnect và resume/idempotency**, vì không thể giữ một connection vĩnh viễn khi node bị release.
4. Đặt `terminationGracePeriodSeconds` phù hợp thời lượng request và `preStop` chỉ khi cần, không cộng thêm `sleep` một cách mù quáng.
5. Không lưu session, upload dang dở hoặc queue state chỉ trong RAM/hostPath của node sẽ bị xóa.
6. Theo dõi thời gian drain và tỷ lệ lỗi trước/sau hoạt động scale-in.

### 15.2. PDB bảo vệ điều gì?

**PodDisruptionBudget (PDB)** giới hạn số Pod có thể bị gián đoạn đồng thời trong các **voluntary disruptions** sử dụng eviction API, như drain node được thực hiện đúng quy trình.

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: shop-api-pdb
  namespace: shop
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: shop-api
~~~

Với HPA có `minReplicas: 3`, PDB `minAvailable: 2` cho phép một số hoạt động bảo trì tự nguyện làm gián đoạn tối đa số Pod phù hợp khi còn ít nhất hai Pod khỏe.

**Nhưng PDB có giới hạn:**

- PDB **không ngăn Pod mất đột ngột** do ECS chết, mất AZ hoặc OOM.
- PDB **không trực tiếp hạn chế Deployment rolling update** theo cùng cách nó hạn chế eviction; Deployment có chiến lược `maxUnavailable` riêng.
- PDB có thể **ngăn node scale-in** nếu không còn cách evict Pod mà vẫn đạt budget. Đó có thể là kết quả **đúng** để giữ sẵn sàng, không phải autoscaler hỏng.
- Nếu đặt `minAvailable` bằng số replicas nhỏ nhất, drain có thể bị chặn vô thời hạn, cần thiết kế headroom hoặc maintenance procedure.

### 15.3. Cẩn trọng với dữ liệu cục bộ

ACK cảnh báo node được thu hẹp có thể bị release, làm dữ liệu **hostPath, ephemeral filesystem và local disk** mất. Đối với ứng dụng bán hàng:

| Loại dữ liệu | Nơi nên đặt | Ghi chú scale-in |
| --- | --- | --- |
| Session đăng nhập | Redis/session store hoặc token stateless có kiểm soát | Không phụ thuộc một Pod |
| Đơn hàng | RDS và backup/PITR phù hợp | Không đặt duy nhất trên volume cục bộ |
| Ảnh/tệp upload | OSS hoặc NAS/PV theo yêu cầu | Upload đang dở phải có cơ chế resume |
| Job/queue state | Message queue + idempotency | Worker bị dừng có thể chạy lại job |
| Log | SLS/centralized logging | Flush đúng hạn trước termination |
| Cache | Redis hoặc cache có thể tái tạo | Có thể để local nếu chấp nhận mất |

StatefulSet/PVC có thể cần AZ cố định và attach hạn chế; không giả định một node mới ở AZ khác tự gắn được volume cũ. Với dữ liệu quan trọng, xem riêng kiến trúc storage và quy trình backup.

## 16. Sự khác biệt khi scale-in giữa Cluster Autoscaler và GOATScaler

Hai giải pháp ACK có những tham số và annotation **khác nhau**. Không copy cấu hình từ bài blog về `cluster-autoscaler` rồi mong GOATScaler đọc cùng annotation.

| Tình huống | Node auto scaling (Cluster Autoscaler) | Node instant scaling (GOATScaler) |
| --- | --- | --- |
| Xác định node có thể xóa | Đánh giá sử dụng requests và khả năng evict/reschedule | Đánh giá threshold, trigger delay và ràng buộc eviction |
| Chặn thu hẹp một node | Annotation `cluster-autoscaler.kubernetes.io/scale-down-disabled: "true"` theo tài liệu | Annotation `goatscaler.io/scale-down-disabled: "true"` |
| Ngăn evict một Pod | `cluster-autoscaler.kubernetes.io/safe-to-evict: "false"` trong các điều kiện hỗ trợ | `goatscaler.io/safe-to-evict: "false"` |
| PDB và kube-system | Có thể cản scale-in | Có thể cản scale-in |
| Node mới thêm quá gần | Có các thời gian bảo vệ/cooldown theo config | Tài liệu GOATScaler nêu bảo vệ node mới trong một khoảng thời gian |
| Tháo node cưỡng bức | Không nên làm theo tutorial khi chưa đánh giá | Có cơ chế taint force-delete nhưng **không dùng cho lab thông thường**, có thể gây mất dữ liệu |

Đọc các annotation như **cơ chế bảo vệ có chủ đích**, không thêm đại trà để giữ node mãi và ngăn tiết kiệm. Với GOATScaler, lệnh cho ví dụ node đã có quyền:

~~~bash
# CHỈ đọc để xem annotation trong sandbox hoặc môi trường quản trị được phép.
kubectl describe node <node-name>

# Ví dụ thao tác bảo vệ node theo GOATScaler, chỉ dùng khi đã phê duyệt:
# kubectl annotate node <node-name> goatscaler.io/scale-down-disabled=true
~~~

Nếu không rõ cluster dùng giải pháp nào, xem **Node Scaling Plan/add-on hiện hành trong ACK console**. Chưa biết add-on thì không thay annotation quy mô lớn.

## 17. SLO và capacity buffer: scale kịp lúc mới có ích

HPA tăng số Pod dựa trên **metric đã xuất hiện**, nhưng người dùng cần ứng dụng chịu tải ngay lúc traffic spike. Để giảm trễ:

- Giữ **baseline Pods** và một phần **node capacity trống** cho burst nhỏ.
- Với khuyến mãi định trước, dùng **scheduled pre-scaling/CronHPA hoặc tăng node pool trước giờ cao điểm** theo cơ chế được hỗ trợ.
- Giảm thời gian **image pull** bằng image gọn, registry ACR gần Region, cache và đúng egress.
- Tránh Spring Boot startup quá lâu bằng cấu hình/lifecycle hợp lý, readiness chính xác, kiểm soát DB migrations.
- Tối ưu Pod `requests` dựa trên load test, vì requests quá cao tạo Pending không cần thiết, quá thấp tạo overcommit.
- Cấu hình ALB/Ingress, RDS, Redis và queue cũng phải đủ năng lực; chỉ thêm Pod không nâng số DB connections an toàn.

### 17.1. Ví dụ quyết định baseline

Giả định:

- Peak có thể đạt **1.000 request/giây** trong vài giây.
- Mỗi Pod phục vụ **100 request/giây** ở mục tiêu p95/5xx đã benchmark.
- Node mới và Pod Ready cần tổng cộng **60–180 giây** theo đo đạc riêng.

Nếu giữ 3 Pods, capacity ban đầu theo giả định chỉ khoảng 300 RPS; trước khi node mới sẵn sàng, ứng dụng có thể quá tải. Với giờ flash sale đã biết, nên **pre-scale lên ít nhất 10 Pods** cộng headroom thay vì chỉ chờ HPA phản ứng. Các số này chỉ minh họa cách suy nghĩ; không dùng làm benchmark chung cho Spring Boot hoặc ACK.

### 17.2. HPA sử dụng CPU request, không phản ánh trực tiếp RPS

Nếu một endpoint gọi RDS trong 300 ms nhưng chỉ dùng 5 ms CPU, tăng concurrency có thể làm latency tăng mà CPU vẫn thấp. Ngược lại, một job mã hóa tệp CPU-bound có thể làm CPU cao nhưng request người dùng không nhiều. Chọn HPA metric theo *bottleneck* thật; kết hợp SLO/error budget để đánh giá.

## 18. Các rủi ro tài nguyên cloud khi ACK tự thêm node

Node autoscaling được kích hoạt bởi scheduler nhưng cuối cùng phải **tạo ECS thật**. Những giới hạn sau không thể được sửa bằng một thay đổi HPA:

| Hạ tầng | Khi thiếu | Cách phòng ngừa |
| --- | --- | --- |
| **VPC/vSwitch IP** | ECS/ENI mới không nhận IP | Sizing từng AZ, dự phòng cho rollout và failover |
| **Terway Pod vSwitch IP** | Node chạy nhưng Pod CNI báo lỗi cấp IP | Pod vSwitch đủ rộng, thêm pool theo quy trình |
| **ENI/private IP per ECS** | Pod không có IP dù node còn CPU | Chọn instance family/mode phù hợp |
| **ECS instance stock** | ESS không tạo được loại máy mong muốn | Nhiều instance types, nhiều AZ, fallback hợp lệ |
| **vCPU/ECS quotas** | Scale-out bị hạn chế ngay khi yêu cầu | Quota Center và tăng hạn trước cao điểm |
| **RAM service role** | Component không có quyền tạo node | Authorize đúng managed role, audit |
| **ACR/image registry/NAT** | ECS vào cluster nhưng Pod `ImagePullBackOff` | Private registry, NAT/endpoint, image pull secret |
| **CSI/ESSD AZ limits** | Pod Stateful/PVC không attach được | Chọn đúng zone/disk topology |
| **RDS/Redis/service quotas** | Thêm Pod làm tăng downstream connections | Connection pooling, rate limit, circuit breaker |
| **Load balancer/Ingress** | Pod Ready nhưng client vẫn timeout | Kiểm tra Service endpoints, ALB listener/backend và routing |

### 18.1. Nguyên tắc kiểm tra theo AZ

Không lấy tổng IP còn dư trong VPC để khẳng định hai AZ đều có capacity. Một Terway pod vSwitch AZ-A hết IP có thể khiến Pod tại AZ-A không khởi tạo, dù pod vSwitch AZ-B vẫn dư. Một PVC gắn với cloud disk AZ-A không thể tùy tiện di chuyển sang AZ-B để tận dụng CPU.

### 18.2. Mạng riêng và nguồn image

Node và Pod private thường cần đường truy cập ACR, OSS, SLS và API được phép qua endpoint private hoặc **NAT Gateway/EIP**. Với Terway, SNAT có thể cần bao phủ cả **node vSwitch và Pod vSwitch**; với Flannel, chủ yếu là node vSwitch theo datapath. Sau khi thêm subnet mới, phải cập nhật các route/SG/SNAT tương ứng, nếu không Pod mới có thể chỉ chạy nội bộ.

## 19. Metric, log và các lệnh kiểm tra trước khi thử scale

### 19.1. Kiểm tra Kubernetes Resource Metrics API

~~~bash
kubectl get apiservice v1beta1.metrics.k8s.io
kubectl top nodes
kubectl top pods -A

# Khi metrics không khả dụng:
kubectl describe apiservice v1beta1.metrics.k8s.io
kubectl -n kube-system get pods -o wide
~~~

Nếu APIService `Available=False` hoặc `kubectl top` báo metrics unavailable, phải kiểm tra thành phần metrics của ACK, certificate/connectivity/RBAC và logs của chính nó. Không sửa HPA `averageUtilization` để bù cho metrics mất.

### 19.2. Quan sát HPA và scheduler

~~~bash
kubectl -n shop get hpa shop-api-hpa -w
kubectl -n shop describe hpa shop-api-hpa
kubectl -n shop get deploy shop-api
kubectl -n shop get pods -l app=shop-api -o wide
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl describe node <node-name>
kubectl get nodes -L topology.kubernetes.io/zone -o wide
~~~

Các lệnh minh họa yêu cầu thay `<node-name>` và namespace thật. Chúng không làm tăng replicas hay sửa cấu hình, phù hợp cho quan sát có quyền.

### 19.3. Đọc Events đúng tầng

| Event/condition | Diễn giải ban đầu | Điều tra tiếp |
| --- | --- | --- |
| HPA `AbleToScale=True`, `ScalingActive=True` | Có thể điều khiển replicas, metrics hợp lệ | So current/target/desired và `behavior` |
| HPA `FailedGetResourceMetric` | Lỗi lấy resource metrics hoặc thiếu request | Metrics API, Pod resources, readiness |
| HPA `ScalingActive=False` | HPA không thể tính metric/scale | `kubectl describe hpa` |
| Pod `FailedScheduling` | Scheduler chưa xếp được | `Insufficient cpu/memory`, taints/affinity/PVC |
| Pod `FailedCreatePodSandBox` | Tạo sandbox/CNI lỗi | Terway/Flannel, pod IP, ENI, node networking |
| Pod `ImagePullBackOff` | Registry/auth/egress không phù hợp | ACR credentials, NAT, image reference |
| Node provisioning failed | Scaler/ESS chưa tạo node | Quota, stock, IP, permissions, max nodes |
| PDB eviction bị từ chối | Drain làm số Pod Ready thấp hơn budget | PDB, app replicas, scheduling room |

**Không đánh đồng `Pending` với autoscaler hoạt động.** Chỉ những Pod có thể được giải quyết bằng node mới và được scaler hỗ trợ mới kích hoạt node provisioning.

## 20. Lab A: quan sát HPA điều chỉnh replicas

**Phạm vi:** cluster **sandbox/staging** được phê duyệt, đủ quyền tạo namespace và Deployment, có Resource Metrics API hoạt động. Bài chỉ cung cấp manifest và lệnh; không tự tạo tài nguyên Alibaba Cloud.

### 20.1. Mục tiêu lab

- Tạo Deployment HTTP đơn giản.
- Thiết lập `requests.cpu`, HPA CPU mục tiêu 50%.
- Tạo tải **nhỏ, có giới hạn** để quan sát sự thay đổi replicas.
- Đọc `kubectl get/describe hpa` và hiểu trường hợp không scale.

Để tiết kiệm công dựng image Java, bài dùng image `registry.k8s.io/hpa-example` của ví dụ Kubernetes. **Nếu cluster ở Region không kéo được image này**, chuẩn bị một bản image đã được phê duyệt trong ACR/private mirror hoặc một ứng dụng demo tương đương. Không bỏ kiểm soát registry và không mở network public tùy tiện.

### 20.2. Manifest lab

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: ack-scale-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: php-apache
  namespace: ack-scale-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: php-apache
  template:
    metadata:
      labels:
        app: php-apache
    spec:
      containers:
        - name: php-apache
          image: registry.k8s.io/hpa-example
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 200m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: php-apache
  namespace: ack-scale-lab
spec:
  type: ClusterIP
  selector:
    app: php-apache
  ports:
    - port: 80
      targetPort: 80
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: php-apache
  namespace: ack-scale-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: php-apache
  minReplicas: 2
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 120
~~~

Các thông số requests/limits và `scaleDown` được chọn **cho mục đích học**, không phải cấu hình production tốt nhất cho ứng dụng thực tế.

### 20.3. Triển khai và quan sát

~~~bash
# Giả định người học đã lưu manifest trên vào file ack-scale-lab.yaml.
kubectl apply -f ack-scale-lab.yaml

kubectl -n ack-scale-lab rollout status deployment/php-apache
kubectl -n ack-scale-lab get pods -o wide
kubectl -n ack-scale-lab get svc
kubectl -n ack-scale-lab get hpa
kubectl -n ack-scale-lab describe hpa php-apache
kubectl -n ack-scale-lab top pods
~~~

Nếu HPA `TARGETS <unknown>/50%`, đọc Events, kiểm requests và Resource Metrics API. Đừng tạo tải cho đến khi endpoint demo Ready.

### 20.4. Tạo tải có giới hạn

Sau khi xác nhận đúng sandbox, có thể chạy **một Pod** sinh lưu lượng thấp, tự dừng sau tối đa **600 request**:

~~~bash
# Chỉ dùng ở ACK lab được phê duyệt; không chạy trên public/prod endpoint.
kubectl -n ack-scale-lab run load-generator \
  --image=busybox:1.36 --restart=Never --rm -it -- \
  /bin/sh -c 'i=0; while [ "$i" -lt 600 ]; do wget -q -O- http://php-apache/ > /dev/null; i=$((i+1)); sleep 0.2; done'
~~~

Theo cấu hình, lệnh này gửi tối đa khoảng **5 request/giây** trong khoảng **2 phút** cộng độ trễ request, không phải công cụ load test hiệu năng. HPA **có thể không scale** nếu CPU không vượt target; khi đó kết quả không phải lỗi. Có thể giảm/đổi cấu hình **trong sandbox được phép** để nghiên cứu, nhưng không bỏ giới hạn thời gian/tốc độ và không làm tăng chi phí ngoài budget.

Mở cửa sổ quan sát khác:

~~~bash
kubectl -n ack-scale-lab get hpa php-apache -w
kubectl -n ack-scale-lab get pods -o wide
kubectl -n ack-scale-lab describe hpa php-apache
~~~

**Kỳ vọng kiểm chứng:** HPA thấy CPU tăng sẽ điều chỉnh replicas trong 2–6; sau khi tải dừng, hệ thống có thể chờ stabilization trước khi giảm. Nếu không có biến động vì tải nhẹ, nêu điều kiện môi trường và dữ liệu đo được, **không tự báo lab đã scale thành công**.

### 20.5. Dọn lab

~~~bash
# Chỉ xóa namespace lab do bạn tạo, sau khi xác minh không chứa tài nguyên của người khác.
kubectl delete namespace ack-scale-lab
~~~

Phải kiểm tra các Deployment/Pod mẫu đã biến mất, node pool có quay về mức phù hợp sau delay và không còn tài nguyên phát sinh phí ngoài ý muốn.

## 21. Lab B: khi HPA tăng Pods nhưng ACK cần thêm worker nodes

**Mục tiêu:** hiểu tầng scheduler/node scaling, không dùng CPU load không kiểm soát để buộc node mới xuất hiện. Lab này cần **node pool Auto** được cấu hình trong ACK và có budget. Không thực hiện trên production.

### 21.1. Chuẩn bị node pool

1. Bật một giải pháp node scaling từ ACK console (`cluster-autoscaler` hoặc GOATScaler).
2. Tạo node pool `web-elastic-lab` với **min=1, max=3** cho sandbox nhỏ (chỉ ví dụ, tùy capacity/quota).
3. Chọn pay-as-you-go ECS, hai vSwitch/AZ nếu được hỗ trợ, đủ node IP, Pod IP và quotas.
4. Chọn node type có **allocatable** đủ cho ít nhất một Pod demo sau overhead.
5. Kiểm component/node scaling logs và xác minh quyền ESS trước khi kiểm thử.

### 21.2. Một workload kiểm capacity

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: capacity-probe
  namespace: ack-scale-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: capacity-probe
  template:
    metadata:
      labels:
        app: capacity-probe
    spec:
      containers:
        - name: nginx
          image: nginx:1.27-alpine
          resources:
            requests:
              cpu: 500m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~

Trong sandbox có node pool nhỏ, tăng replicas **từng đợt và có giới hạn**, ví dụ lên 4 rồi 8. **Không** gắn HPA vào `capacity-probe`, để việc thay đổi trực tiếp replicas không tranh quyền điều khiển.

~~~bash
kubectl apply -f capacity-probe.yaml
kubectl -n ack-scale-lab get pods -l app=capacity-probe -o wide

# Chỉ khi đã xác nhận ngân sách, max node, permission và đủ khả năng phục hồi:
kubectl -n ack-scale-lab scale deployment/capacity-probe --replicas=8

kubectl -n ack-scale-lab get pods -l app=capacity-probe -o wide
kubectl -n ack-scale-lab get events --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~

**Không bảo đảm 8 replicas sẽ kích hoạt node scale-out**: nếu cluster hiện còn chỗ, tất cả có thể chạy ngay. Nếu Pod Pending do node không đủ requests, kiểm tra ACK scaling activity để thấy scaler có tìm được node pool phù hợp hay không. Nếu Pending vì image pull, PVC, quota hay Pod quá lớn, autoscaler có thể không tạo node.

### 21.3. Quan sát scale-in sau lab

Giảm replicas `capacity-probe` về 2 rồi xem node autoscaler có đánh giá node nhàn rỗi và drain được không:

~~~bash
kubectl -n ack-scale-lab scale deployment/capacity-probe --replicas=2
kubectl -n ack-scale-lab get pods -l app=capacity-probe -o wide
kubectl get nodes -o wide
~~~

Node **không nhất thiết biến mất ngay** do scale-in delay, PDB, Pod hệ thống, local storage, min nodes hoặc cơ chế GOATScaler. Không tắt các cơ chế an toàn chỉ để ép một kịch bản demo thành công.

### 21.4. Dọn môi trường

Xóa riêng Deployment demo, xác minh node pool/min/max, logs và hóa đơn. Nếu namespace dùng chung Lab A chỉ được xóa sau khi **không còn workload của người khác**:

~~~bash
kubectl -n ack-scale-lab delete deployment capacity-probe
kubectl -n ack-scale-lab get all
~~~

## 22. Bảng kiểm thử HPA và node scaling từ đầu đến cuối

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| H01 | HPA CPU có đủ requests và metrics | HPA hiển thị target hiện tại/đích hợp lệ |
| H02 | CPU tăng đủ thời gian | Replicas tăng nhưng không vượt `maxReplicas` |
| H03 | CPU giảm | Replicas giảm theo stabilization/rate policy, không dưới `minReplicas` |
| H04 | Thiếu CPU requests | HPA lỗi tính utilization; phải sửa manifest |
| H05 | Metrics API mất | HPA báo `unknown`/failed metric; alert và fallback capacity |
| H06 | Có hai HPA cùng target | Phát hiện cấu hình sai, chỉ giữ một HPA |
| H07 | HPA cần Pod thêm và node còn chỗ | Pod Scheduled; **không cần** thêm ECS |
| N01 | HPA thêm Pod nhưng node hết allocatable | Pod Pending/Unschedulable; node scaler đánh giá pool Auto |
| N02 | Pool Auto có chỗ, vSwitch/IP/stock hợp lệ | Có node mới, Pod chuyển Running/Ready |
| N03 | Pool chạm `maxNodes` | Không thể tăng vượt max; có cảnh báo thiếu capacity |
| N04 | Pod request lớn hơn một node pool có thể phục vụ | Không tạo nhiều node vô ích để chứa một Pod quá lớn |
| N05 | PVC ràng buộc AZ không phù hợp | Pending, không có node tương thích; cần xử lý topology |
| N06 | Một AZ hết Pod vSwitch IP Terway | CNI cấp IP thất bại; alert theo AZ |
| N07 | RAM role/scaling component lỗi | Node provisioning fails và có log/alert |
| D01 | Tải giảm, replicas giảm | Có thể gom workload và xét node scale-in |
| D02 | PDB không cho evict thêm | Node scale-in bị hoãn; SLO tiếp tục được bảo vệ |
| D03 | Node bị scale-in với Pod có local hostPath state | Phải kiểm chứng dữ liệu không quan trọng hoặc đã externalize |
| D04 | Chạy rollout trong lúc autoscaling | Pods mới Ready trước khi xóa cũ; không vi phạm SLO |
| C01 | HPA vượt tải backend RDS | Phát hiện DB saturation, không chỉ tăng Pods |
| C02 | Giờ cao điểm kết thúc | Capacity/chi phí quay về baseline theo policy, không còn orphan ECS |

**Tiêu chí nghiệm thu:** báo cáo phải có **timestamp, replicas hiện tại/mong muốn, Pending reasons, số node theo pool/AZ, health của Pods, latency/error rate và hoạt động ESS/GOATScaler**, không chỉ ảnh chụp `kubectl get hpa`.

## 23. Runbook: khi HPA hoặc node pool “không scale”

### 23.1. HPA không tăng replicas

1. Kiểm `kubectl get hpa` và `kubectl describe hpa`; xác định `TARGETS` là số hay `unknown`.
2. Kiểm `scaleTargetRef` đúng Deployment/namespace, không có HPA thứ hai điều khiển nó.
3. Kiểm metrics-server/adapter, Resource Metrics API, Prometheus mapping và RBAC tương ứng.
4. Kiểm **CPU/memory requests** cho toàn bộ containers được dùng trong metric; tránh request 0/thiếu.
5. So current vs target, **tolerance**, min/max và rate/stabilization.
6. Kiểm Pods chưa Ready hoặc thiếu metrics; thuật toán HPA có thể thận trọng để tránh scale sai.
7. Đo CPU/RPS/latency thật. Nếu CPU thấp nhưng backend DB nghẽn, sửa metric hoặc downstream chứ không ép CPU target xuống vô hạn.

### 23.2. HPA đã tăng replicas, Pod lại Pending

1. `kubectl describe pod` để đọc chính xác `FailedScheduling`, `Insufficient cpu/memory`, affinity/taints/PVC.
2. Kiểm node `Allocatable` và tổng `Allocated resources` trong `kubectl describe node`.
3. Đối chiếu requests của Pod với instance type nhỏ nhất/lớn nhất mà node pool Auto có thể tạo.
4. Kiểm node pool có **Scaling Mode Auto** và component cluster-level đã bật không.
5. Kiểm pool min/max, vSwitch/AZ, RAM role, ECS quotas/stock, IP/ENI và scaling activities.
6. Với GOATScaler, xem event `ProvisionNode`/`ProvisionNodeFailed` và logs add-on; với Cluster Autoscaler xem logs tương ứng.
7. Nếu node có nhưng Pod không Ready, kiểm `ImagePullBackOff`, CNI, startup/readiness; đó **không còn là lỗi thiếu node**.

### 23.3. Node không scale-in khi tải giảm

1. Kiểm HPA đã giảm replicas chưa; `minReplicas`, memory metric và scale-down stabilization có giữ Pods không?
2. Kiểm node pool `minNodes`, scale-in threshold/delay và chính sách chỉ xóa node trống.
3. Đánh giá PDB, Pods trong kube-system, DaemonSets, local storage, `safe-to-evict` và annotation bảo vệ node.
4. Kiểm `nodeAffinity`, zone-bound PVC và khả năng **đặt lại tất cả Pods** ở node còn lại.
5. Kiểm node pool có **subscription ECS** hoặc billing đặc thù không release như dự kiến.
6. Không cưỡng bức xóa node khi chưa có kế hoạch draining/backup; đặt mục tiêu tiết kiệm chi phí **sau** bảo toàn dữ liệu và SLO.

## 24. Quan sát, cảnh báo và giới hạn hiệu quả

Một dashboard vận hành autoscaling nên nhìn **bốn tầng**:

| Tầng | Metrics/tín hiệu | Khi nào cảnh báo? |
| --- | --- | --- |
| **Người dùng/SLO** | RPS, p95/p99 latency, HTTP 5xx, success rate | SLO vượt ngưỡng, kể cả CPU bình thường |
| **Ứng dụng/HPA** | HPA desired/current, CPU utilization vs target, `ScalingActive`, restart/OOM, Ready Pods | `unknown` lâu, desired=max, lỗi Pod |
| **Scheduler/Node** | Pending/Unschedulable Pods, node allocatable, resource requests, capacity by AZ, PDB blocked | Pending kéo dài hoặc autoscaler không tạo node |
| **Cloud/ESS** | Node pool current/min/max, scaling activity failed, ECS quota/stock, ENI/Pod IP, NAT/EIP | Scale-out fail, IP sắp hết, chi phí tăng bất thường |

Trong ACK, kết hợp **CloudMonitor**, **Managed Service for Prometheus**, **SLS/Log Center**, events Kubernetes và **ActionTrail** cho thay đổi cấu hình. Khi điều tra, lưu cùng `clusterId`, namespace, workload, nodePoolId, AZ, thời điểm UTC và correlation ID request để nối metric ứng dụng với activity hạ tầng.

### 24.1. Các cảnh báo nên có

- HPA `desiredReplicas` đạt `maxReplicas` nhưng p95/5xx vẫn vượt SLO.
- HPA metrics `unknown` kéo dài hoặc `ScalingActive=False`.
- Pod Pending/Unschedulable vượt ngưỡng thời gian.
- Node auto scaling provisioning thất bại do stock/quota/IP hoặc role.
- VPC node vSwitch / Terway Pod vSwitch còn IP dưới mức headroom cho peak.
- Node pool chạm `maxNodes` liên tục.
- OOMKilled, `CrashLoopBackOff`, `ImagePullBackOff`, readiness failures tăng trong scale event.
- Chi phí ECS, NAT, ALB và logs tăng vượt budget hoặc không hạ sau peak.

### 24.2. Những con số không nên tối ưu riêng lẻ

Không chỉ tối ưu “CPU trung bình gần 100%” vì sẽ không còn buffer cho spike. Không chỉ tối ưu “số node ít nhất” vì một node quá tải có thể làm tăng lỗi toàn dịch vụ. Không chỉ tối ưu “HPA tăng thật nhanh” nếu image pull và backend DB khiến Pods không Ready.

Phải đo **latency, error rate, time-to-ready, time-to-scale-out và cost-per-request** đồng thời.

## 25. Chi phí: HPA giảm Pods chưa chắc làm hóa đơn giảm

Giả định một cluster đã có 10 ECS worker trong pool cố định. HPA giảm từ 40 xuống 12 Pod; nếu node pool ở **Manual** hoặc scaler không thể thu hẹp, vẫn còn **10 ECS được tính phí**. HPA tiết kiệm CPU/RAM allocatable, nhưng chi phí compute chỉ giảm khi các ECS dư được release theo chính sách phù hợp.

Mô hình chi phí đơn giản:

~~~text
Monthly total ≈
    Σ(ECS node instance-hours × price)
  + ECS disks / snapshots
  + ACK cluster management fee (nếu edition có)
  + ALB / NLB / CLB + EIP / Internet traffic
  + NAT Gateway / bandwidth / cross-zone transfer
  + RDS / Redis / OSS / ACR
  + CloudMonitor / Managed Service for Prometheus / SLS logs
  + operating overhead
~~~

| Quyết định | Lợi ích | Cần giám sát |
| --- | --- | --- |
| HPA min phù hợp | Giảm Pods khi tải thấp | Không giảm dưới HA baseline |
| Node pool Auto | Giảm ECS khi có node dư | PDB, scale-in delay, billing/disk data |
| Nhiều ECS instance types/AZ | Giảm nguy cơ thiếu stock | Tính ổn định, capacity và giá thực |
| Image gọn, startup nhanh | Giảm thời gian scale-out | App readiness, test image/version |
| Scheduled pre-scaling | Chịu spike dự đoán được | Khoảng thời gian trả phí thêm |
| Spot ECS cho workload chịu gián đoạn | Có thể rẻ hơn | Bị thu hồi; cần fallback capacity |
| Externalize session/storage | Scale-in an toàn | RDS/Redis/OSS cũng phát sinh phí |
| Tối ưu retention logs | Giảm phí SLS | Không phá yêu cầu audit/truy nguyên |

**Không có một cấu hình min/max tối ưu chung.** Chọn theo SLO, peak dự kiến, khả năng failover, giá thực tại Region và cách tính phí của từng sản phẩm. Node instant scaling có thể tối ưu fragmentation, nhưng vẫn có thể thiếu stock hoặc bị hạn bởi quota.

## 26. Case study: Spring Boot flash sale trên ACK

**Bối cảnh giả định:** cửa hàng tại Việt Nam phục vụ bình thường 200 RPS và có flash sale 1.200 RPS trong hai giờ. `shop-api` là Java/Spring Boot Deployment sau ALB Ingress, RDS lưu đơn hàng, Redis lưu session/cache, OSS chứa ảnh và ACR lưu image. Workload có những đặc điểm:

- Một Pod phục vụ ổn định **120 RPS** tại p95 theo giả định load test.
- Một Pod request **500m CPU và 1 GiB memory**.
- Thời gian sẵn sàng Pod mới từ khi được schedule là **25 giây** theo giả định.
- Một node 4 vCPU/8 GiB có **6 Pod slots** sau khi trừ resource reserved như ví dụ mục 13.
- Cluster có **2 AZ** và có yêu cầu bảo vệ trải nghiệm khi một node lỗi.

### 26.1. Tính số Pods

\[
\text{Pods tại peak} \approx
\left\lceil \frac{1200}{120}\right\rceil
=10\text{ Pod}.
\]

Cộng margin **30%** cho bất ổn và deploy:

\[
N_{\text{planned}}=\lceil10\times1.30\rceil=13\text{ Pod}.
\]

Chọn `HPA minReplicas=3`, `maxReplicas=15` là một thiết kế khởi đầu để kiểm thử, **không** bảo đảm flash sale nếu đột ngột tăng từ 3 lên 13 trước khi các Pod mới Ready. Trước giờ sale, có thể pre-scale baseline lên **13 Pods** theo lịch và trả về HPA bình thường sau khi peak hết.

### 26.2. Tính nodes

Với **6 Pod/node** theo giả định:

\[
\text{Số node để chạy 13 Pods} =
\left\lceil \frac{13}{6} \right\rceil = 3\text{ node}.
\]

Ba node có thể đủ **resource requests**, nhưng chưa chắc đủ **HA/AZ failover**. Nếu một node mất, hai node còn lại chỉ có 12 slots theo giả định, thấp hơn 13. Vì vậy cần **N+1 capacity** hoặc chấp nhận thời gian tạo node mới; một thiết kế có thể duy trì **4 node ở peak** và phân tán đa AZ. Khi mất cả một AZ, có thể cần nhiều hơn, phải tính riêng số node còn sống.

### 26.3. Cấu hình đề xuất để thí nghiệm

1. Node pool general pay-as-you-go `min=2`, `max=8`, hai AZ với IP/ENI đủ và nhiều ECS types tương đương.
2. HPA CPU `target=60%`, `min=3`, `max=15`, scale-down stabilization 300 giây; dùng RPS metric nếu benchmark chứng minh CPU không dự báo nghẽn.
3. `readiness`, `startupProbe`, graceful SIGTERM, PDB `minAvailable=2`, topology spread ở cả hai AZ.
4. Redis/RDS/OSS ngoài node; RDS connection pool có giới hạn chung khi thêm nhiều Pods.
5. Trước flash sale: tạo capacity đủ trước, kiểm tra ACK scaling activities và Kubernetes Pending, không chờ scale-out phút đầu.
6. Sau sale: giảm pre-scale policy, để HPA thu hẹp Pod, theo dõi node scaler drain/scale-in và kiểm tra billing.
7. Log và metrics: HPA/Pod/node pool, ALB 5xx, p95, queue lag, RDS saturation và SLS.

### 26.4. Những điều kiện làm mô hình thất bại

| Tình huống | Hệ quả | Phương án |
| --- | --- | --- |
| Node pool chạm maxNodes | 13 Pods có thể Pending nếu thiếu slots | Kiểm tra dự toán và hạn max trước peak |
| Một pod vSwitch Terway hết IP | Pod không nhận IP dù CPU còn | Mở rộng pod pool đúng AZ; giám sát IP |
| `requests` CPU quá cao | Scheduler tưởng thiếu capacity | Benchmark/rightsizing và kiểm rollout |
| RDS max connections bị vượt | Thêm Pods làm lỗi nhanh hơn | Giới hạn pool, xem RDS metric và backpressure |
| HPA memory-only cho JVM | Giữ nhiều Pods sau peak | Xem CPU/RPS + resource rightsizing |
| PDB quá nghiêm | Node scale-in không xảy ra | Thiết kế PDB/replicas phù hợp, không xóa cưỡng bức |
| HPA chạy cùng GitOps ép replicas | Dao động dù traffic ổn định | Định rõ ownership của scale target |
| Một AZ mất mà AZ khác thiếu node IP | Không phục hồi theo SLO | Dự phòng AZ, diễn tập failover |

**Kết quả đạt:** khi thực nghiệm có kiểm soát, 95th-percentile latency và success rate trong SLO, Pod Ready đạt mục tiêu, node pool không chạm quota, replica count thu hẹp hợp lý sau tải và không mất dữ liệu khi node bị release.

## 27. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách đúng |
| --- | --- | --- |
| “CPU ECS cao thì ACK chắc chắn thêm node” | Node scaling chủ yếu xem Unschedulable Pods | HPA tạo nhu cầu Pod, node scaler tạo capacity khi cần |
| “Bật HPA là tự tạo ECS” | HPA chỉ sửa replicas | Bật và cấu hình node pool Auto/ACK node scaling |
| “Bật node scaling là ứng dụng có thêm replicas” | Node mới chỉ tăng nơi có thể schedule | Có HPA hoặc kế hoạch replicas |
| Không đặt CPU requests | HPA utilization không tính được | Đặt requests thực tế cho các container |
| Dùng CPU limits làm mẫu số HPA | Mẫu số là CPU requests | Đọc đúng HPA metric |
| HPA có hai controller cùng target | Tranh chấp `spec.replicas` | Một HPA/target và ownership GitOps rõ |
| `minReplicas: 1` cho API HA | Một Pod là SPOF | Baseline theo SLO/AZ/PDB |
| Chỉ bật HPA memory cho JVM nhiều cache | Memory không giảm sau traffic | Đo CPU/RPS/concurrency phù hợp |
| Coi mọi Pending là thiếu node | Có thể là PVC/taints/quota/image/secret | Đọc Events và scheduler reason |
| Chọn node pool min/max bằng số HPA replicas | Pod/node packing không 1:1 | Tính allocatable/requests/overhead/ENI |
| Max node cao nhưng Pod vSwitch nhỏ | Pod thiếu IP | Kiểm IP/ENI từng AZ |
| Chạy `cluster-autoscaler` và GOATScaler đồng thời | Không được ACK hỗ trợ | Chọn một Node Scaling Plan |
| Scale-in bằng cách xóa ECS thủ công | Dữ liệu/log/Pods có thể mất | ACK node pool + drain/PDB |
| Xem PDB bảo vệ mất AZ | PDB không chặn involuntary disruption | HA thật, replicas và AZ capacity |
| Lưu session trên `hostPath` | Scale-in xóa node làm mất session | Redis/OSS/RDS hoặc thiết kế stateful phù hợp |
| Xem giảm Pod là giảm phí ECS | Node vẫn chạy nếu pool Manual hoặc drain bị chặn | Kiểm scaling activities, node count và billing |
| Chọn image lớn mà cần phản ứng tức thì | Image pull/boot tăng thời gian Ready | ACR, image gọn, capacity buffer |
| Thử load vô hạn trên production | Sự cố/chi phí ngoài ý muốn | Lab rate-limited và budget |

## 28. Câu hỏi tự kiểm tra

**1. HPA và ACK node auto scaling khác nhau thế nào?** HPA tăng/giảm replicas theo metrics, ACK scaler tăng/giảm ECS worker nodes theo nhu cầu scheduling và các điều kiện scale-in.

**2. Khi HPA muốn 10 Pods và node còn đủ chỗ, ACK có bắt buộc tạo node không?** Không; scheduler có thể xếp các Pod mới lên node hiện có.

**3. CPU HPA target 60% được tính theo CPU request hay CPU limit?** Theo CPU **request**, không theo limit.

**4. Vì sao `kubectl get hpa` hiển thị `unknown`?** Có thể metrics-server/API lỗi, thiếu requests hoặc Pod không có metrics phù hợp; đọc HPA Conditions/Events.

**5. Vì sao HPA scale Pods nhưng nhiều Pod Pending?** Node thiếu allocatable hoặc ràng buộc affinity/taints/PVC/IP/quota/stock ngăn scheduling.

**6. HPA giảm Pods thì node pool có luôn giảm ngay không?** Không. Scale-in có delay, minNodes, PDB, scheduling constraint và khả năng drain.

**7. Cluster Autoscaler và GOATScaler có thể chạy đồng thời không?** Không; theo tài liệu ACK, chỉ một component node scaling hoạt động trong cluster.

**8. PDB có bảo vệ khi một AZ mất đột ngột không?** Không; PDB chủ yếu kiểm soát voluntary disruptions/evictions.

**9. Có thể ép maxReplicas lên 100 để xử lý RDS nghẽn không?** Không nên; tăng Pods có thể làm DB connection saturation nặng hơn.

**10. Vì sao phải tính Node allocatable chứ không phải tổng 4 vCPU/8 GiB?** OS, kubelet, networking và system Pods sử dụng/dự trữ một phần tài nguyên.

**11. Thêm một ECS worker mới có tự tăng Pod replicas không?** Không. Replica count do workload controller/HPA quản lý.

**12. HPA CPU có tự scale tới 0 khi không có traffic không?** Không trong cấu hình HPA cơ bản; cần cơ chế event-driven/scale-to-zero chuyên biệt nếu muốn.

**13. Vì sao một Pod request 8 vCPU không chạy được trên hai node 4 vCPU?** Scheduler xếp **một Pod lên một node**; tài nguyên của nhiều node không gộp thành một Pod.

**14. Điều gì xảy ra với file trên hostPath khi node bị release?** Dữ liệu local có thể mất; cần externalize hoặc backup theo đúng chính sách.

**15. Khi nào nên pre-scale thay vì chỉ HPA?** Khi spike có lịch rõ và thời gian Pod/node provisioning dài hơn mức chờ mà SLO cho phép.

## 29. Tài liệu tham khảo chính thức

Các tài liệu dưới đây dùng để đối chiếu tính năng theo **ACK edition, Kubernetes version, node pool mode, Region** và ngày cập nhật. Không suy từ một ví dụ về số giây scale-out, giới hạn instance hoặc giá rằng mọi cluster đều có kết quả giống nhau:

1. [Alibaba Cloud ACK – Auto scaling overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-overview/) – phân biệt workload scaling/compute scaling, HPA, CronHPA, node scaling.
2. [Alibaba Cloud ACK – Using Horizontal Pod Autoscaling (HPA)](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/horizontal-pod-autoscaling) – requests, min/max replicas, CPU/memory và console.
3. [Alibaba Cloud ACK – Node scaling overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/overview-of-node-scaling/) – unschedulable Pod, node auto scaling, GOATScaler, điều kiện chọn giải pháp.
4. [Alibaba Cloud ACK – Enable node autoscaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-of-nodes) – thiết lập Cluster Autoscaler, node pool Auto, quyền dịch vụ.
5. [Alibaba Cloud ACK – Enable node instant scaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/enable-node-instant-scaling) – GOATScaler, Node Scaling Plan, scale-in settings và event.
6. [Alibaba Cloud ACK – Node auto scaling FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-node-auto-scaling) – scheduling constraint, route/instance, scale-in, Pod requests và PDB.
7. [Alibaba Cloud ACK – Node instant scaling FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-node-instant-scaling) – GOATScaler limits, annotations và scale-in blocked.
8. [Alibaba Cloud ACK – Create and manage node pools](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-node-pool) – Scaling Mode Auto/Manual, min/max nodes, vSwitches và config rollout.
9. [Alibaba Cloud ACK – Manually scale node pools](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/scale-a-node-pool) – Expected Nodes và ảnh hưởng đến ECS/disk khi scale-in.
10. [Alibaba Cloud ACK – Workload auto scaling FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-workload-auto-scaling) – lỗi HPA `unknown` và scale behavior.
11. [Alibaba Cloud ACK – HPA using GPU metrics](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/enable-auto-scaling-based-on-gpu-metrics-1) – Prometheus Adapter, Custom Metrics API và GPU.
12. [Kubernetes – Horizontal Pod Autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/) – thuật toán, CPU requests, metric tolerance, multiple metrics, `behavior`/stabilization.
13. [Kubernetes – Horizontal Pod Autoscaling walkthrough](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/) – ví dụ `hpa-example` và lệnh quan sát.
14. [Kubernetes – Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) – PDB, eviction, voluntary/involuntary disruptions.
15. [Kubernetes – Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) – requests, limits, capacity/allocatable, OOM/throttling.
16. [Kubernetes – Assign Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) – node selector, node affinity, anti-affinity, topology.

**Tổng kết:** một chiến lược co giãn ACK an toàn cần **hai vòng điều khiển phối hợp**: HPA chọn số **Pod** cần phục vụ lưu lượng, còn ACK node scaling tạo năng lực **ECS worker node** để scheduler đặt các Pod đó. Hiệu quả thực tế phụ thuộc **metrics chính xác, resource requests phù hợp, node pool Auto có min/max và ECS stock đủ, VPC/ENI/Pod IP theo AZ, readiness, PDB/drain, backend data capacity, giám sát SLO và kiểm soát phí**. Không tuyên bố “autoscaling thành công” chỉ từ một lần tăng replica count; phải chứng minh Pod Ready, người dùng được phục vụ và hệ thống thu hẹp an toàn sau tải.
