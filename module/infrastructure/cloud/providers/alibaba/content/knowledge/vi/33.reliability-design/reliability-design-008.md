# Capacity headroom và kế hoạch đáp ứng tải tăng đột biến trên Alibaba Cloud

## 1. Mục tiêu và tình huống thực tế

Một ứng dụng có thể chạy ổn định ở mức CPU 50% vào ngày thường nhưng vẫn bị quá tải trong vài phút khi bắt đầu chiến dịch khuyến mại, có một dịch vụ bên ngoài ngừng phản hồi hoặc mất một availability zone (AZ). Tăng số replica sau khi hệ thống đã nghẽn đôi khi quá muộn: pod cần thời gian khởi động, node ACK mới cần thời gian cấp phát, RDS có giới hạn kết nối và hàng đợi có thể đã tích lũy backlog. **Capacity headroom** là phần năng lực dự phòng có thể sử dụng để hấp thụ biến động trước khi cơ chế mở rộng hoàn thành.

Trong chương **Thiết kế độ tin cậy** của module `CLOUD_PROVIDERS_ALIBABA`, bài này tập trung vào tính toán dự phòng, chuẩn bị khả năng mở rộng và ứng phó lưu lượng tăng đột biến cho hệ thống Alibaba Cloud: VPC, ALB, ECS, ACK, ApsaraDB RDS, OSS, cache, queue, serverless, RAM, CloudMonitor, ARMS và SLS. Mục tiêu không chỉ “chịu được nhiều request” mà còn **duy trì SLO, kiểm soát chi phí và giới hạn tác động khi một thành phần hỏng**.

Sau bài học, người học có thể:

1. Phân biệt capacity, utilization, headroom, burst capacity, failure reserve và tốc độ scale-out.
2. Tính replica/node dự phòng từ kết quả load test ở ngưỡng SLO, thay vì chỉ dùng CPU trung bình.
3. Xây kế hoạch cho ba kịch bản: tải thông thường, spike/flash sale và mất AZ hoặc dependency.
4. Phối hợp Kubernetes HPA với node scaling trong ACK; lựa chọn scheduled/predictive pre-scaling khi có lịch sự kiện.
5. Thiết kế ECS Auto Scaling và kiểm tra các giới hạn ALB, RDS, cache, queue, mạng, quota, credential.
6. Thiết kế backpressure, rate limiting, load shedding và degradation có kiểm soát khi tài nguyên chưa kịp tăng.
7. Đo hiệu quả headroom qua load test, spike test, chaos/failure drill, observability và phân tích chi phí.

**Tình huống xuyên suốt:** hệ thống `commerce` có dịch vụ Spring Boot `order-api` trên ACK, ALB làm entrypoint, RDS MySQL làm system of record, Tair/Redis làm cache, OSS chứa hóa đơn và queue xử lý tác vụ bất đồng bộ. Vào 20:00 UTC có chương trình flash sale, tải dự kiến từ **600 RPS** lên **1.500 RPS** trong vài chục giây. Các con số, SLO và cấu hình bên dưới đều là **giả định của bài lab**, không phải định mức mặc định của Alibaba Cloud.

## 2. Capacity headroom thực sự là gì?

**Capacity** phải được định nghĩa theo một mức chất lượng: một hệ thống có thể xử lý 3.000 request/s nhưng p95 latency lên 10 giây thì không có nghĩa nó có năng lực phục vụ 3.000 RPS theo SLO 400 ms.

Các thuật ngữ:

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **SLO-constrained capacity** | Throughput lớn nhất hệ thống đạt trong ngưỡng latency/error rate đã đặt | 120 RPS/pod khi p95 dưới 400 ms |
| **Current demand** | Mức tải thực tế, thường đo bằng RPS, jobs/s, GB/s hoặc concurrency | 600 RPS |
| **Utilization** | Tỷ lệ dùng một nguồn lực, ví dụ CPU hoặc IOPS | 65% CPU / 80% DB IOPS |
| **Headroom tuyệt đối** | Chênh lệch giữa năng lực phục vụ an toàn và tải hiện tại | 180 RPS |
| **Headroom tương đối** | Phần dự phòng so với năng lực an toàn hoặc so với tải, cần nêu mẫu số | 180/780 = 23,1% capacity |
| **Warm capacity** | Pod/node/instance đã sẵn sàng hoặc gần sẵn sàng nhận traffic | Pod Ready chưa dùng hết throughput |
| **Cold capacity** | Năng lực có thể cấp thêm nhưng phải chờ scale-out | ECS instance mới hoặc ACK node mới |
| **Failure reserve** | Phần dự phòng để vẫn đạt SLO khi mất node/AZ/dependency | Duy trì 1.500 RPS sau khi mất một AZ |
| **Quota/inventory headroom** | Khả năng thực sự tạo tài nguyên trong quota và nguồn cung vùng | ECS IP/instance type/node quota |

**Đơn vị cần nhất quán.** Công thức dành cho request đồng nhất không dùng trực tiếp để tính năng lực cho job xử lý ảnh, batch AI hoặc upload OSS: các loại công việc khác nhau có CPU, memory, I/O và thời gian giữ kết nối khác nhau. Nên phân nhóm workload hoặc dùng **weighted work units** khi mức tiêu hao rất khác nhau.

### 2.1. Các công thức cơ bản

Với `C_safe` là throughput an toàn của hệ thống theo SLO và `D` là demand hiện tại:

```text
absolute_headroom = C_safe - D
headroom_as_fraction_of_capacity = (C_safe - D) / C_safe
headroom_as_fraction_of_demand   = (C_safe - D) / D    (D > 0)
```

Hai tỷ lệ phần trăm dùng **mẫu số khác nhau**. Ví dụ `C_safe = 780 RPS`, `D = 600 RPS` thì dự phòng là 180 RPS, tương đương **23,1% công suất an toàn** hoặc **30% demand hiện tại**. Nếu báo cáo “headroom 30%”, phải chỉ rõ đó là phần trăm tính trên demand.

Với một giới hạn mục tiêu của tài nguyên, ví dụ CPU ở `u_target = 0,65`, có thể ước lượng cần thêm tài nguyên theo công thức sơ bộ:

```text
replicas_required ≈ ceil(peak_demand / (measured_capacity_per_pod * safety_factor))
```

**Safety factor** là phần năng lực được phép sử dụng theo kết quả thử tải, không nhất thiết bằng CPU target của HPA. Nếu throughput của pod được đo tại 100% CPU nhưng p95 vượt SLO, không lấy 100% đó làm capacity an toàn. Để dễ hiểu, các ví dụ sau giả sử kết quả benchmark cho `120 RPS/pod` tại mức tải tham chiếu và nhóm chọn chỉ sử dụng 65% mức này khi quy hoạch. Thực tế phải xác nhận quan hệ giữa CPU, RPS và latency trước khi áp dụng.

### 2.2. Headroom không chỉ nằm ở CPU

```mermaid
flowchart LR
    U[Traffic đột biến] --> ALB[ALB / gateway]
    ALB --> APP[ACK / ECS - order-api]
    APP --> DB[(RDS: CPU, IOPS, connections)]
    APP --> CACHE[(Tair: memory, throughput)]
    APP --> MQ[(Queue: backlog, consumers)]
    APP --> OSS[(OSS: request/network limits)]
    APP --> EXT[Payment / third-party API]
    M[ARMS / CloudMonitor / SLS] -. đo SLO và saturation .-> ALB
    M -. đo SLO và saturation .-> APP
    M -. đo SLO và saturation .-> DB
    M -. đo SLO và saturation .-> CACHE
```

Throughput của chuỗi phụ thuộc bị giới hạn bởi **nút cổ chai**, không bằng tổng năng lực của các dịch vụ. Ứng dụng tăng từ 10 lên 30 pod nhưng RDS chỉ phục vụ tối đa 900 query/s có thể làm timeout tăng chứ không cải thiện số đơn hàng hoàn tất.

## 3. Từ SLO và workload tới kế hoạch capacity

### 3.1. Thu thập workload profile

Trước khi tính số máy hoặc pod, lập inventory:

| Dữ liệu cần thu | Mục đích | Nguồn |
| --- | --- | --- |
| RPS/TPS trung bình, p95, p99 và đỉnh ngắn | Nhận biết mức tải và tốc độ biến thiên | ALB/gateway, ARMS |
| Latency p50/p95/p99, 4xx/5xx, timeout | Xác định ngưỡng phục vụ an toàn | ARMS, SLS, synthetic checks |
| CPU, memory, GC pause, thread pool, connection pool | Biết mức saturation của Java và pod | Micrometer/JVM metrics, ACK |
| Số replica Ready, Pending, thời gian start và scale | Biết năng lực có thể sử dụng ngay | Kubernetes events, HPA, node scaling |
| RDS CPU/IOPS/throughput, active/max connections, slow SQL | Định lượng ràng buộc tầng dữ liệu | RDS metrics, CloudMonitor |
| Cache hit ratio, evictions, connection count | Phát hiện dịch vụ cache trở thành nút cổ chai | Tair/Redis monitoring |
| Queue ingress/egress rate, backlog, oldest message age | Xem khả năng hấp thụ tải và độ trễ nghiệp vụ | Queue metrics |
| IP/vSwitch, ECS quota và inventory, node pool bounds | Biết có thể mở rộng thật không | ACK/ECS, quotas, VPC |
| Lịch marketing/flash sale và dữ liệu lịch sử | Chuẩn bị pre-warm | Lịch nghiệp vụ và metrics lịch sử |

Nên lưu **mẫu tải đa dạng**: đọc giỏ hàng, tạo đơn, thanh toán, upload hóa đơn, cache hit/miss và các yêu cầu kéo dài. Một benchmark chỉ gọi `/health` không đại diện cho đường tạo đơn hàng qua RDS.

### 3.2. Định nghĩa SLO cho hệ thống mẫu

Ví dụ:

- Trong cửa sổ điều hành flash sale, **HTTP 5xx dưới 1%** đối với endpoint tạo đơn hàng.
- p95 API tạo đơn hàng **dưới 400 ms** trong điều kiện backend trả về kết quả đồng bộ.
- Tối thiểu **99% giao dịch có kết quả xác định** (thành công hoặc từ chối nghiệp vụ có lý do) thay vì treo chờ không giới hạn.
- Với tác vụ bất đồng bộ, **oldest message age dưới 2 phút** và backlog giảm về mức nền sau đợt cao điểm trong khoảng đã cam kết.

Đây là SLO giả định. Tổ chức cần phân biệt error rate đo theo **HTTP attempt** với tỷ lệ **giao dịch duy nhất** khi client retry. Một HTTP 429 được thiết kế để load shed không phải HTTP 500, nhưng vẫn là yêu cầu không được phục vụ ngay và phải được tính trong trải nghiệm khách hàng phù hợp.

## 4. Ví dụ định lượng: cần bao nhiêu pod để chịu 1.500 RPS?

Giả sử load test trong staging có cấu hình tương tự production cho thấy một pod `order-api` chạy ổn định ở **120 RPS tại ngưỡng benchmark đã chấp nhận**. Để có buffer, kế hoạch chỉ dùng **65%** khả năng này trước khi chuẩn bị scale tiếp:

```text
conservative_capacity_per_pod = 120 × 0.65 = 78 RPS

normal_demand = 600 RPS
peak_demand   = 1,500 RPS

pods_for_normal = ceil(600 / 78)   = 8 pods
pods_for_peak   = ceil(1500 / 78) = 20 pods
```

Nếu hiện có 10 pod Ready, kế hoạch dành năng lực an toàn `10 × 78 = 780 RPS`. Khi demand đạt 600 RPS, headroom 180 RPS chỉ hấp thụ được phần đầu của spike, chưa đủ cho 1.500 RPS. Vì vậy **HPA có thể tăng lên 20 pod nhưng phải hoàn thành trước khi phần headroom cũ bị tiêu thụ**.

**Cảnh báo:** phép tính `120 × 0,65` chỉ là mô hình minh họa. Nếu “120 RPS/pod” đã được đo là **SLO-constrained capacity** ở mức CPU thấp, tiếp tục nhân 0,65 có thể quá thận trọng. Ngược lại, nếu 120 RPS làm p95 vượt SLO, 78 cũng chưa chắc an toàn. Quyết định thực phải dựa trên **đường cong throughput–latency–resource**, không lấy một hệ số tùy ý để thay cho load test.

### 4.1. Lấy dự phòng cho mất một availability zone

Giả sử `order-api` phân tán đều trên **3 AZ**, và bài toán yêu cầu **sau khi mất trọn một AZ vẫn phục vụ 1.500 RPS** bằng số pod đã sẵn sàng, chưa chờ tạo thêm node. Với 30 pod được chia **10 pod/AZ**, sau mất một AZ còn **20 pod**:

```text
surviving_pods = 30 - 10 = 20
conservative_capacity_after_AZ_loss = 20 × 78 = 1,560 RPS
peak_demand = 1,500 RPS
remaining_headroom = 60 RPS
```

Phương án 30 pod chỉ là **ví dụ về phân bố đồng đều** và giả định phần hạ tầng còn lại còn đủ ALB, IP, network, RDS và cache để phục vụ 1.500 RPS. Nếu trong 30 pod có 17 pod đặt cùng một AZ thì khi mất AZ đó chỉ còn 13 pod, kế hoạch không đạt. Bởi vậy phải cấu hình topology spread, pod anti-affinity hoặc node placement được hỗ trợ và **đo vị trí pod thực tế**.

Nếu muốn chịu mất AZ nhưng **không duy trì sẵn 30 pod**, có thể chọn phương án rẻ hơn: giữ 20 pod và cho node scaling bù năng lực sau vài phút. Phương án đó có **degraded service window**; chỉ phù hợp nếu RTO/SLO cho phép. Không gọi đây là thiết kế “không mất capacity khi mất AZ”.

### 4.2. Dự phòng theo vùng và quota

Một kế hoạch trên giấy chỉ đạt khi có thể provision tài nguyên:

- Node pool có giới hạn `min/max` tương ứng với nhu cầu peak + failure reserve.
- VSwitch có đủ IP, ENI/pod IP và các giới hạn mạng theo CNI.
- ECS instance types có inventory phù hợp trong nhiều zone; không phụ thuộc một instance family quá khan hiếm.
- Account/region còn quota ECS, EIP/NAT hoặc các quota dịch vụ liên quan.
- HPA, node scaling và cluster control plane vận hành được trong mức scale dự kiến.
- Image được ACR cấp quyền pull và không tạo bottleneck khi nhiều node tải đồng thời.

## 5. Quan trọng hơn replica count: thời gian phản ứng

**Thời gian scale-out hoàn tất** là chuỗi nhiều bước:

```mermaid
sequenceDiagram
    participant Traffic as Traffic spike
    participant Metric as Metrics / HPA
    participant Sched as Kubernetes Scheduler
    participant Node as ACK Node Scaling / ECS
    participant Pod as Spring Boot Pod
    participant LB as Service / ALB
    Traffic->>Metric: RPS/CPU tăng
    Metric->>Sched: HPA tăng desired replicas
    Sched->>Node: Pod Pending nếu thiếu node
    Node-->>Sched: Node mới Ready sau khi provision
    Sched->>Pod: Schedule + pull image
    Pod->>Pod: JVM start, warm cache, readiness
    Pod-->>LB: Endpoint Ready
    LB-->>Traffic: Bắt đầu nhận request
```

Gọi `T_detect` là độ trễ phát hiện metric, `T_HPA` là điều chỉnh replicas, `T_node` là cấp node khi cần, `T_pod` là image pull/JVM startup và `T_route` là cập nhật endpoint/ALB:

```text
T_scale_ready ≈ T_detect + T_HPA + T_node + T_pod + T_route
```

Đây là mô hình thời gian **tuyến tính hóa để lập kế hoạch**; thực tế có bước song song, retry và jitter. Cần đo từ lúc spike bắt đầu đến lúc **pod mới thực sự nhận request thành công**, không chỉ tới lúc HPA tăng desired replica hoặc ECS instance được tạo.

Nếu tải tăng từ 600 lên 1.500 RPS trong 20 giây, nhưng mất 4 phút để tăng từ 10 lên 20 pod Ready, **cold capacity không cứu được 3–4 phút đầu**. Lúc này phải có warm headroom, pre-scale theo lịch, queue/buffer hoặc cơ chế giảm tải có kiểm soát.

### 5.1. Headroom bằng “thời gian chịu đựng”

Với một burst được hấp thụ bởi hàng đợi, có thể ước tính:

```text
backlog_growth_rate = arrival_rate - processing_rate   (nếu dương)
time_until_queue_limit ≈ free_queue_capacity / backlog_growth_rate
```

Ví dụ queue còn chỗ cho 18.000 tác vụ, incoming 1.000 jobs/s và consumer xử lý 700 jobs/s: backlog tăng 300 jobs/s, đạt 18.000 sau khoảng **60 giây** nếu điều kiện giữ nguyên. Nếu consumer chỉ được scale sau 3 phút, queue không đủ đệm; cần backpressure trước khi đến ngưỡng này.

Một queue không có giới hạn dung lượng hoặc thời gian chờ có thể che vấn đề bằng cách tạo **latency không giới hạn**. Headroom phải tính cả **độ trễ chấp nhận được của người dùng** chứ không chỉ số message có thể chứa.

## 6. Hai lớp autoscaling trên ACK: workload và compute

Tài liệu Alibaba Cloud ACK phân biệt:

1. **Workload scaling:** thay số pod hoặc tài nguyên pod thông qua Kubernetes HPA hoặc giải pháp khác.
2. **Compute resource scaling:** thay số node hoặc bổ sung compute thông qua node auto scaling/node instant scaling hoặc phương án tương ứng.

HPA tăng replicas không tự bảo đảm có node để chạy. Node scaling có thể bổ sung capacity khi pod `Pending` nhưng cần node pool, quota, inventory và thời gian khởi động. ACK có các cơ chế scaling khác nhau theo phiên bản cluster; tài liệu chính thức nêu **node auto scaling và node instant scaling không được chạy đồng thời như hai thành phần scale node trong cùng cluster**.

### 6.1. Cấu hình Deployment có resource requests và probes

Manifest minh họa cho môi trường lab `commerce`; cần có namespace, image từ ACR và cấu hình mạng/secret thích hợp trước khi dùng:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: commerce
spec:
  replicas: 10
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
        version: v1
    spec:
      terminationGracePeriodSeconds: 45
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: order-api
      containers:
        - name: order-api
          image: registry.example.invalid/team/order-api:v1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 500m
              memory: 768Mi
            limits:
              memory: 1Gi
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
```

`registry.example.invalid` chỉ là placeholder; sử dụng ACR repository và image digest thật đã được cho phép. Endpoint Actuator cần được bật theo phiên bản Spring Boot và security config của app. `topologySpreadConstraints` với `ScheduleAnyway` chỉ là **ưu tiên phân bố**, không bảo đảm 3 AZ cân bằng để vượt qua failure drill. Nếu cần hard guarantee, phải đánh giá `DoNotSchedule`, zone capacity, số zone thật sự có node và khả năng scheduling khi AZ lỗi; hard constraint có thể khiến pod Pending trong tình huống thiếu capacity.

### 6.2. HPA autoscaling/v2 theo CPU

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: order-api
  namespace: commerce
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-api
  minReplicas: 10
  maxReplicas: 30
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
        - type: Pods
          value: 4
          periodSeconds: 60
      selectPolicy: Max
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 20
          periodSeconds: 60
```

**Điểm dễ nhầm:** `averageUtilization: 65` là mục tiêu **CPU usage so với CPU resource request** của các pod, không phải mục tiêu 65% của `limits.cpu` hay 65% so với số vCPU toàn node. Vì vậy phải đặt `resources.requests.cpu` có ý nghĩa; nếu request quá thấp, HPA có thể tăng replicas quá sớm, nếu request quá cao, hệ thống có thể scale quá chậm hoặc khó schedule.

Thuật toán HPA về mặt nguyên tắc sử dụng tỷ số metric hiện tại so với mục tiêu, ví dụ:

```text
desiredReplicas ≈ ceil(currentReplicas × currentCPUUtilization / targetCPUUtilization)
```

Ví dụ 10 replicas, usage 91% so với CPU request và target 65% → `ceil(10 × 91/65) = 14` trước khi xét policy, tolerance, metrics chưa có, cooldown và các giới hạn thực tế. Trong Kubernetes, logic không đơn giản chỉ tăng đúng theo công thức ở mọi trường hợp. `maxReplicas: 30` là **trần**, không phải cam kết ACK tạo đủ 30 pod.

Về `behavior`, cấu hình `scaleUp` chỉ cho phép mức tăng tối đa theo từng cửa sổ policy, không biến thời gian khởi động node/JVM thành tức thời. `scaleDown.stabilizationWindowSeconds: 300` giúp tránh giảm quá sớm khi burst vừa kết thúc nhưng vẫn có nguy cơ dao động nếu workload khác thường. Giá trị phải được thử với tải thực tế.

### 6.3. Điều kiện để HPA hữu ích

- Metrics API hoặc hệ thống custom/external metrics phù hợp phải hoạt động; `kubectl top` và trạng thái HPA cần đọc được CPU/memory.
- Pod có `requests.cpu` hợp lý; readiness và startup không đánh lừa HPA.
- Workload thực sự **scale theo replica**; nếu bottleneck là DB, lock hoặc external API, thêm pod có thể làm tình hình xấu đi.
- HPA `minReplicas` được chọn theo **warm headroom**, `maxReplicas` phải cân bằng với RDS, quota và ngân sách.
- Nếu dùng scheduled scale, CronHPA hoặc controller riêng, phải kiểm tra cơ chế phối hợp và **nguồn quyền sở hữu trường replicas**; hai bộ điều khiển sửa replicas không có thiết kế rõ có thể gây dao động.
- Với độ tải I/O-bound, CPU có thể thấp khi latency rất cao; cần cân nhắc **custom metrics** như RPS/pod, concurrency, queue age hoặc in-flight requests khi bộ metrics adapter hỗ trợ.

### 6.4. Node scaling không tự chữa mọi pod Pending

ACK node auto scaling/instant scaling tăng node khi scheduler không tìm được tài nguyên phù hợp theo chính sách. Nhưng một pod có thể Pending vì:

| Nguyên nhân | Cách xử lý |
| --- | --- |
| `requests` lớn hơn `allocatable` của mọi loại node pool | Chọn node instance type phù hợp hoặc giảm request sau benchmark |
| `max nodes` của node pool đã đạt | Review bound và quota, nâng theo kế hoạch |
| Không đủ địa chỉ IP/ENI/vSwitch | Mở rộng kế hoạch CIDR và IP, kiểm tra CNI |
| Taint/toleration/node affinity không khớp | Sửa scheduling policy có review |
| AZ thiếu inventory ECS instance type | Có nhiều instance types/zone trong node pool nếu khả dụng |
| Image pull lỗi hoặc container CrashLoopBackOff | Node scaling không khắc phục lỗi image/app |
| Storage PVC chưa bind hoặc volume giới hạn AZ | Kiểm tra topology storage, CSI, PV/PVC |

Tài liệu ACK cũng nhấn mạnh **allocatable** của node thấp hơn tổng vCPU/RAM quảng cáo do kubelet, OS, CNI và system daemons cần tài nguyên. Không lập kế hoạch bằng cách chia đúng 16 GiB/768 MiB rồi giả định dùng trọn 16 GiB cho workload.

### 6.5. MinReplicas và quy hoạch headroom theo failure mode

Nếu muốn tối thiểu 10 pod đang sẵn sàng để chịu nhu cầu ngày thường, `minReplicas: 10` giữ warm capacity đó, nhưng **không bảo đảm 10 pod vẫn available khi mất node/AZ**. Node pool, scheduling và PDB phải được quy hoạch cùng số replica, số AZ và giới hạn ứng dụng. PDB giúp giảm voluntary disruptions; nó không thay thế capacity khi sự cố không tự nguyện làm mất AZ hoặc node.

## 7. Pre-scaling trước sự kiện có lịch

**Reactive autoscaling** phát hiện tải đã tăng rồi mới cấp tài nguyên. Với flash sale được biết trước vào 20:00, nên **pre-warm**:

1. Đo lịch sử spike hoặc load test mô phỏng để xác định `target warm replicas`, node capacity và DB capacity.
2. Chọn thời điểm bắt đầu pre-scale dựa trên `T_scale_ready` có biên dự phòng, ví dụ trước sự kiện đủ lâu để tất cả pod Ready.
3. Tăng `minReplicas` hoặc desired capacity bằng một thay đổi có quản trị; đồng thời chuẩn bị node pool và cache/warm JVM theo cách an toàn.
4. Xác minh ALB healthy targets, throughput, RDS connection, Tair hit ratio và headroom thực tế.
5. Trong sự kiện để reactive HPA tiếp tục bảo vệ khi demand vượt dự báo, trong phạm vi `maxReplicas` và quota.
6. Sau sự kiện, giảm từ từ; không hạ ồ ạt khi queue còn backlog, connection còn bận hoặc batch jobs đang chạy.

ACK có các giải pháp workload scaling theo lịch như CronHPA ở những cấu hình được hỗ trợ. Với CronHPA kết hợp HPA, phải đọc tài liệu tính tương thích và kiểm tra quyền điều khiển replicas; một cách khác là **thay đổi minReplicas tạm thời trong Git/IaC rồi revert**, có approval và audit.

**Không dùng scheduled pre-scale thay cho kiểm tra dự báo.** Sự kiện có thể bị hoãn, người dùng đến sớm hoặc chiến dịch kéo dài hơn kế hoạch. Reactive metrics và runbook thủ công vẫn cần thiết.

## 8. ECS Auto Scaling cho workload không chạy trên ACK

Một hệ thống Spring Boot khác có thể chạy trực tiếp trên ECS phía sau ALB. Khi đó **Auto Scaling scaling group** quản lý vòng đời instance theo `min/max`, cấu hình instance/launch template, VPC/vSwitch và scaling rules. CloudMonitor metrics có thể kích hoạt event-triggered scaling; scheduled scaling hữu ích khi biết trước tải.

```mermaid
flowchart LR
    C[CloudMonitor alarm / Schedule] --> AS[Auto Scaling Group]
    AS --> ECS[ECS instances mới]
    ECS --> BOOT[Cloud-init / app startup]
    BOOT --> HEALTH[Health check Ready]
    HEALTH --> ALB[ALB Server Group]
    USER[Client] --> ALB
```

Các bước khái niệm:

1. Tạo scaling group cho đúng **VPC và nhiều vSwitch/AZ** nếu mục tiêu chịu mất AZ.
2. Chọn instance configurations có image, RAM role, security group, startup/bootstrap và network đúng.
3. Đặt `minimum/maximum` và có thể thêm scheduled hoặc event-triggered scaling rules.
4. Tích hợp ALB server group theo tính năng được hỗ trợ; kiểm tra instance chỉ phục vụ sau khi app/health check sẵn sàng.
5. Đo thời gian từ scaling event tới instance thực sự nhận request, bao gồm cloud-init/JVM startup.
6. Thiết kế lifecycle hooks, connection draining và cách scale-in an toàn.

**Cần lưu ý cooldown:** theo hướng dẫn Auto Scaling Alibaba Cloud, cooldown mặc định/được cấu hình chủ yếu giới hạn **scaling requests từ event-triggered tasks** sau một scaling activity; thao tác scheduled/manual hoặc một số hình thức khác có thể không bị chặn bởi cooldown đó. Đừng suy luận rằng cooldown luôn ngăn được mọi thay đổi trong toàn scaling group. Kiểm tra quy tắc và phiên bản sản phẩm đang dùng.

Một ECS scale-out thành công không bảo đảm ứng dụng Ready nếu cloud-init thất bại, tải image chậm, kết nối RDS lỗi hoặc health check ALB sai. Luôn theo dõi **healthy backends** sau scale, không chỉ `instance count`.

## 9. Những giới hạn không thể giải quyết chỉ bằng thêm pod

### 9.1. ALB/Ingress và network

ALB là điểm phân phối traffic nhưng không phải băng thông hay số request **vô hạn**. Phải kiểm tra khả năng/giới hạn theo edition, zone, LCUs hoặc cơ chế billing đang dùng, rule/connection/TLS handshake, backend health, quota, WAF/rate limit và đường đi ALB → ACK.

Khi scale pod, cần đảm bảo Service/Ingress cập nhật healthy endpoints và hệ thống có đủ địa chỉ IP. Một burst nhiều kết nối mới có đặc tính khác burst nhiều request trên keep-alive connections; benchmark phải gần với traffic thật.

Các vấn đề cần quan sát:

- Active/new connections, request rate và response code tại ALB.
- Latency gateway so với application, health check và backend availability.
- Kích thước request/response, TLS handshake, keep-alive, websocket và long-running requests.
- VPC/vSwitch IP, NAT gateway/SNAT capacity, bandwidth và DNS nếu phụ thuộc bên ngoài.
- Giới hạn WAF/rate limiting có thể chặn traffic hợp lệ; phân biệt 429/4xx do chính sách với 5xx do hệ thống.

### 9.2. ApsaraDB RDS: connection pool có thể tăng nhanh hơn DB capacity

Tài liệu RDS nhấn mạnh giới hạn **CPU, RAM, IOPS, storage throughput và max connections**. Với 10 pod, HikariCP `maximumPoolSize = 20`, số kết nối tối đa từ `order-api` có thể tới:

```text
10 pods × 20 connections/pod = 200 connections
30 pods × 20 connections/pod = 600 connections
```

Giả sử RDS instance chỉ có ngân sách vận hành an toàn **400 connections tổng** cho mọi service/maintenance, scale lên 30 pod *không* an toàn. Cần đặt budget kết nối cho từng ứng dụng, giữ dự phòng cho hệ thống khác và chạy load test.

Một phương án lab giảm pool thành 8:

```text
30 pods × 8 connections/pod = 240 connections
remaining of hypothetical 400 = 160 connections for other consumers/headroom
```

Nhưng 8 connections/pod có thể tạo queue chờ connection trong ứng dụng và giảm throughput. Phải đo concurrency, DB query duration và queueing chứ không áp công thức 8 như chuẩn chung.

Ví dụ cấu hình Spring Boot (giá trị minh họa):

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 8
      minimum-idle: 2
      connection-timeout: 1500
```

Cấu hình còn phụ thuộc version Spring Boot/HikariCP và đặc tính transaction. Connection timeout quá ngắn có thể làm tăng lỗi khi DB chậm thoáng qua; quá dài có thể khiến HTTP worker kẹt. Đặt timeout theo budget end-to-end và đo trên staging.

RDS một số engine/edition hỗ trợ nâng cấu hình thủ công hoặc autoscaling tài nguyên; tài liệu hiện hành mô tả **automatic performance scaling cho RDS MySQL** và automatic storage expansion ở các engine phù hợp. **Không mặc định mọi RDS engine tự scale compute tức thời** hay scale sẽ chữa slow query, lock contention hoặc hot row. Cần kiểm tra engine, edition, billing, vùng, quota và ảnh hưởng thay đổi cấu hình.

### 9.3. Cache, queue, OSS và dịch vụ bên ngoài

| Phụ thuộc | Bottleneck khi burst | Cách giảm rủi ro |
| --- | --- | --- |
| Tair/Redis | Cache miss storm, hot keys, throughput/connection limit | Cache warming, TTL có jitter, giới hạn concurrent refill, shard theo khả năng |
| MNS/Kafka/queue | Backlog tăng, consumer không kịp, message age lớn | Worker scaling theo queue lag, idempotency, DLQ, giới hạn tải |
| OSS | Rất nhiều request/object, network và key management constraints | Dùng client pooling, retry có backoff, benchmark object size và lưu lượng |
| Payment/external API | Rate limit, latency cao, circuit open | Timeout, circuit breaker, retry budget, degrade, async processing |
| RDS | Connection/IOPS/CPU/lock contention | Query optimize, pool budget, read scaling theo điều kiện, admission control |
| ECS/ACK compute | Node supply/IP/quota/GC/memory | Headroom node, node scaling, prewarm, right-size requests |

Một cache miss storm thường xảy ra khi các key phổ biến hết TTL cùng lúc. Kéo nhiều request xuống RDS có thể vượt DB capacity dù CPU pod còn dư. Cần xét **hệ số khuếch đại**: một request tới API có thể tạo nhiều query DB, Redis operations và network calls; tăng 2 lần RPS không nhất thiết chỉ tăng 2 lần tải dependency.

## 10. Load shedding, rate limiting và graceful degradation

Headroom không phải vô hạn. Trong tình huống spike vượt dự báo, hệ thống phải **từ chối có kiểm soát hoặc trì hoãn công việc ít quan trọng** thay vì để mọi request timeout, làm nghẽn DB và phát sinh retry storm.

### 10.1. Các công cụ phổ biến

| Cơ chế | Mục tiêu | Lưu ý |
| --- | --- | --- |
| **Rate limiting** | Giới hạn RPS theo API, tenant hoặc client | Có thể trả `429 Too Many Requests` với Retry-After phù hợp |
| **Admission control** | Chỉ nhận tối đa một số request đang xử lý | Đặt theo tài nguyên thật, tránh queue vô hạn |
| **Bulkhead** | Tách thread/connection pool theo chức năng | Bảo vệ chức năng cốt lõi khỏi noisy neighbor |
| **Timeout budget** | Chặn request treo lâu, tránh giữ worker vô hạn | Tính theo end-to-end deadline |
| **Circuit breaker** | Ngừng gọi dependency đang lỗi hoặc chậm liên tục | Tránh retry storm và kiểm tra recovery mode |
| **Exponential backoff + jitter** | Giãn retry, tránh đồng bộ retry cùng lúc | Giới hạn tổng số lần retry và thời hạn |
| **Queue/buffer** | Hấp thụ burst với tác vụ không cần phản hồi ngay | Theo dõi backlog age, durability và idempotency |
| **Feature degradation** | Tắt đề xuất, recommendation, analytics không cốt lõi | Giữ đường checkout/order creation |

Ví dụ: nếu RDS quá tải, có thể tạm dừng tính recommendation nhưng tiếp tục xác nhận đơn hàng. Nếu order creation đồng bộ không thể xử lý đủ nhanh, nên trả lỗi có ý nghĩa/rate limit cho các request vượt capacity, hoặc cung cấp cơ chế “đã nhận yêu cầu xử lý sau” **chỉ khi** nghiệp vụ thực sự có hàng đợi bền vững và idempotency, không trả 202 khi chưa lưu được request.

### 10.2. Retry storm làm tăng tải

Giả sử 1.000 request/s, mỗi request lỗi được client retry tối đa 3 lần ngay lập tức. Trong điều kiện xấu, hệ thống có thể nhận thêm nhiều attempt đến mức **4.000 attempts/s** cho cùng 1.000 yêu cầu nghiệp vụ. Đây là ví dụ upper-bound đơn giản; hành vi thực phụ thuộc thành công từng lần và retry policy. Khi app đã quá tải, retry thiếu backoff làm vấn đề nặng hơn.

Nên định nghĩa **retry budget**, exponential backoff với jitter và HTTP status phù hợp; bật idempotency key cho thao tác ghi quan trọng. Không thiết kế “scale mãi cho tới hết lỗi” để xử lý một dependency đang bị nghẽn.

### 10.3. Capacity partitioning theo tenant

Trong SaaS, một tenant tạo burst có thể làm tất cả tenant khác suy giảm. Cân nhắc quota/rate limit theo tenant, bulkhead, queue riêng hoặc node pool/service riêng khi cần. Đặt fairness dựa trên gói dịch vụ và SLO. Chỉ gắn nhãn metric `tenant_id` khi cardinality/chi phí được quản lý; với nhiều tenant, có thể tổng hợp theo tier hoặc cohort và dùng logs có bảo vệ quyền cho điều tra chi tiết.

## 11. Kế hoạch cho ba kịch bản độ tin cậy

### Kịch bản A — Ngày thường và tăng dần

- Normal demand: 600 RPS, target safe utilization ở mức đã benchmark.
- HPA giữ tối thiểu 10 pod Ready, node pool có một phần capacity.
- Nếu tăng chậm lên 750 RPS, HPA có thể scale trong headroom hiện có.
- Đo thời gian scale-out, số pod Ready, ALB 5xx/p95, RDS pool, chi phí pod/node.

**Tiêu chí:** không tăng error rate đáng kể và không có pod Pending kéo dài.

### Kịch bản B — Flash sale có lịch

- Dự báo peak 1.500 RPS, sự kiện bắt đầu lúc 20:00 UTC.
- Từ benchmark 78 RPS/pod theo mô hình minh họa, cần ít nhất 20 pod Ready để phục vụ peak với mức headroom đã chọn.
- Pre-scale theo lịch, xác minh đủ node/IP và warm cache trước thời điểm sự kiện.
- Có HPA ceiling đủ cho sai số dự báo, nhưng không vượt DB connection/quota; dùng rate limit khi cần.
- Quan sát 15–30 phút đầu theo SLO và điều chỉnh theo evidence.

**Tiêu chí:** có bằng chứng pod Ready trước spike, latency/error rate trong ngưỡng, không còn queue backlog vượt mục tiêu.

### Kịch bản C — Mất một AZ trong khi đang peak

- Một trong ba AZ mất node/network, chỉ còn hai AZ tiếp tục phục vụ.
- Nếu yêu cầu không suy giảm SLO trong peak, mô hình 30 pod phân đều 10 pod/AZ còn 20 pod khi mất AZ, đủ khoảng 1.560 RPS theo giả định.
- Nếu mô hình chỉ giữ 20 pod tổng, sau mất AZ có thể không đạt 1.500 RPS trước khi node scaling bù; cần xác nhận đây là hành vi được chấp nhận hay không.
- Kiểm tra RDS, cache, ALB và các dependency **không có single-AZ bottleneck**, cũng như traffic routing đến AZ còn khỏe.
- Thử khôi phục sau AZ trở lại: phân bố lại pod, tránh scale-in/scale-out oscillation, kiểm tra queues và consistency.

**Tiêu chí:** đáp ứng mục tiêu RTO/RPO/SLO đã định; nếu cho phép degraded mode thì mô tả rõ công suất và chức năng còn duy trì.

## 12. Thiết kế load test, spike test và failure drill

Một số đo đơn lẻ “ứng dụng chịu được 2.000 RPS” không đủ. Cần kiểm tra các pha tải và phản ứng của auto scaling.

| Bài test | Mục tiêu | Điều quan sát |
| --- | --- | --- |
| **Baseline** | Xác định năng lực ổn định ở 600 RPS | Latency, 5xx, CPU/RAM, DB connections |
| **Step load** | Tăng 600 → 900 → 1.200 → 1.500 RPS theo bậc | SLO/capacity theo từng mức |
| **Spike test** | Tăng 600 → 1.500 RPS trong 20 giây | Headroom trước scale, lỗi trong vài phút đầu |
| **Soak test** | Giữ tải cao 1–2 giờ hoặc lâu hơn theo yêu cầu | Memory leak, GC, DB saturation, queue growth |
| **Recovery test** | Giảm nhanh từ peak về baseline | Scale-in, drain và ổn định sau tải |
| **Node failure test** | Loại một node lab khỏi pool | Replicas/Service vẫn phục vụ |
| **AZ failure simulation** | Mô phỏng mất khả năng sử dụng zone trong môi trường kiểm soát | Failure reserve, traffic shift, quota/placement |
| **Dependency overload** | Giảm capacity của DB/cache test hoặc mô phỏng latency | Backpressure, circuit breaker, load shedding |

Chỉ thực hiện load/chaos test trên **staging/lab được phép** hoặc production khi đã có change approval, traffic guardrails và kế hoạch ngừng thử. Không gây node disruption có thể ảnh hưởng người dùng thật mà chưa có phê duyệt.

### 12.1. Kịch bản load test có ý nghĩa

- Tỷ lệ endpoint phải gần traffic thật: đọc sản phẩm, tạo đơn, tìm đơn và tác vụ bất đồng bộ.
- Dùng dữ liệu thử, token test và ID giao dịch có cơ chế idempotency.
- Thử cả cache hit, cache miss, RDS slow query và backend timeout.
- Định lượng **arrival rate** thay vì chỉ số concurrent users; một client chậm có thể tạo RPS thấp.
- Dùng nhiều load generator nếu bản thân công cụ tạo tải là bottleneck.
- Kiểm tra trạng thái đầu vào trước mỗi lượt: replicas, warm cache, DB size, node supply, background jobs.

Nếu dùng công cụ benchmark như k6, JMeter, Locust hoặc công cụ được phê duyệt, ưu tiên **ramping arrival rate** và xuất metrics theo thời gian để thấy giai đoạn autoscaler chưa phản ứng kịp. Không tuyên bố throughput cao nếu tỷ lệ request bị timeout/được retry quá lớn.

### 12.2. Quan sát HPA và node scaling trong ACK

Các lệnh **chỉ đọc** phục vụ lab:

```bash
kubectl -n commerce get hpa order-api
kubectl -n commerce describe hpa order-api
kubectl -n commerce get deployment order-api
kubectl -n commerce get pods -l app=order-api -o wide
kubectl -n commerce get events --sort-by=.lastTimestamp
kubectl top pods -n commerce
kubectl get nodes -o wide
```

Lệnh `kubectl top` cần metrics pipeline hoạt động và quyền phù hợp. Với ACK node scaling, xem thêm trạng thái node pool/scale activities trong Console hoặc công cụ quản lý cluster; không dùng số `desired replicas` làm bằng chứng pod đã nhận traffic.

### 12.3. Bảng baseline và sau tối ưu

| Chỉ số | Baseline | Sau thay đổi | Đánh giá |
| --- | --- | --- | --- |
| RPS / request mix | Số đo | Số đo | Cùng điều kiện? |
| HTTP 5xx / timeout | Số đo | Số đo | Đạt SLO? |
| p95/p99 latency | Số đo | Số đo | Ổn định khi tăng tải? |
| Pod Ready / Pending | Số đo | Số đo | Có scheduling bottleneck? |
| Scale detection → Ready | Số giây đo | Số giây đo | Có đủ warm headroom? |
| Node allocatable/CPU/RAM | Số đo | Số đo | Dư capacity thật? |
| RDS pool/IOPS/slow queries | Số đo | Số đo | Dependency có giới hạn? |
| Queue oldest age/backlog | Số đo | Số đo | Có phục hồi sau spike? |
| ALB healthy target/connection | Số đo | Số đo | Routing có ổn định? |
| Chi phí theo giờ và cost/1M request | Ước lượng/đo | Ước lượng/đo | Có hiệu quả kinh tế? |

## 13. Observability và cảnh báo capacity

**CloudMonitor, ARMS và SLS** có thể cung cấp dữ liệu quan trọng; cần kết hợp metrics hạ tầng với metrics theo request và phụ thuộc.

### 13.1. Các chỉ báo nên đặt dashboard/alert

| Tín hiệu | Dùng để phát hiện | Ghi chú |
| --- | --- | --- |
| RPS, traffic ramp rate | Tải tăng nhanh hơn khả năng scale | So tốc độ tăng với `T_scale_ready` |
| HTTP 5xx, p95/p99 | SLO bị ảnh hưởng | Cần baseline, đủ mẫu và định nghĩa request |
| CPU utilization và throttling | Thiếu compute hoặc cấu hình request/limit sai | HPA CPU là % của request |
| Memory/GC/OOM/restarts | Pod không ổn định | Memory không luôn tuyến tính theo traffic |
| HPA desired/current, Pending pod | Autoscaler chưa đạt replica cần | Theo dõi scheduling events và min/max |
| Node allocatable, IP/ENI headroom | Thiếu capacity ở tầng cluster | Không dựa vào tổng vCPU node |
| RDS connections, CPU/IOPS, slow queries | Tầng dữ liệu nghẽn | Đặt guardrail trước khi max DB connections |
| Redis hit ratio, latency | Cache stampede/hot key | Theo dõi theo thao tác và nhóm key |
| Queue backlog age, enqueue/dequeue | Buffer đang đầy hoặc recovery chậm | Age thường quan trọng hơn chỉ count |
| ALB new/active connections, 5xx | Entry layer/tuyến backend nghẽn | Xác định nguồn 5xx từ gateway hay app |
| ECS Auto Scaling activities | Scale không khởi tạo do quota/inventory | Có thể cần kiểm tra failure reason |

**Leading indicator** là chỉ số đưa cảnh báo trước khi tác động lên người dùng (queue age tăng, pod Pending, DB connections gần giới hạn). **Lagging indicator** là 5xx/latency đã xảy ra. Cần cả hai: chỉ theo CPU có thể bỏ sót lỗi khóa DB; chỉ theo 5xx sẽ biết sự cố quá muộn.

### 13.2. Tránh alert fatigue

Không cần cảnh báo mọi lần CPU > 70%. Nên thiết kế alert có hành động rõ:

- RPS tăng với tốc độ vượt khả năng warm capacity trong cửa sổ ngắn.
- HPA đã chạm `maxReplicas` và error rate hoặc latency tăng.
- Pod Pending trên ngưỡng thời gian hợp lý và node scaling có lỗi.
- RDS connection pool gần ngưỡng an toàn **đồng thời** p95 query tăng.
- Queue oldest age vượt SLO, dù tổng queue length chưa lớn.
- SLO burn rate tăng nhanh, cần kích hoạt incident hoặc load-shed.

Threshold và khoảng đo phải được hiệu chỉnh bằng load test; cảnh báo theo một nhãn động như `request_id` gây cardinality lớn và không phù hợp cho metrics.

## 14. Kế hoạch vận hành trước, trong và sau spike

### 14.1. Trước sự kiện: 1–7 ngày và 1–2 giờ

1. **Chốt mục tiêu:** peak RPS, request mix, SLO, lượng đơn hàng và mức suy giảm chấp nhận.
2. **Đo năng lực:** chạy load/spike test trên staging tương đương, lưu curve throughput–latency và scale latency.
3. **Kiểm tra quota:** ECS instance inventory, ACK node pool bounds, VPC IP, ALB, RDS max connections, RAM permissions.
4. **Chốt scaling plan:** min/max pods, node warm pool, cron/scheduled pre-scale, DB pool limit, rate limiting và queue budget.
5. **Chuẩn bị rollback/degradation:** flag tắt tính năng không thiết yếu, ngưỡng load shedding, phương án truyền thông.
6. **Xác nhận phụ thuộc:** RDS/Tair/OSS/payment API quotas, khả năng mở rộng, cache warm, background jobs.
7. **Phân vai:** Incident Commander hoặc Event Commander, app/platform/DBA, người truyền thông, Scribe.
8. **Pre-warm:** tăng replica/node theo plan, chờ Ready, kiểm tra p95, 5xx và synthetic transaction trước cửa sổ peak.

### 14.2. Trong spike: theo dõi và quyết định

```mermaid
flowchart TD
    A[Traffic tăng] --> B{SLO vẫn đạt?}
    B -->|Có| C[Theo dõi RPS, headroom và dependency]
    B -->|Không| D{Nút cổ chai nằm ở đâu?}
    D -->|Pod CPU/replicas| E[HPA / node capacity / prewarm]
    D -->|RDS/cache/queue| F[Giới hạn concurrency, cache, DB, backpressure]
    D -->|ALB/network| G[Kiểm tra routing, connection, quota]
    E --> H[Đo lại error rate, p95, Ready pods]
    F --> H
    G --> H
    H --> B
```

Ưu tiên phương án **giảm tác động** có thể kiểm chứng, không thay nhiều biến cùng lúc. Ghi thời điểm, owner, cấu hình trước/sau, metric và cơ chế rollback. Nếu mở rộng replica làm DB áp lực hơn, dừng tiếp tục scale và dùng rate limit/bulkhead thay vì tăng vô hạn.

### 14.3. Sau spike: phục hồi headroom và tránh scale-in quá sớm

1. Theo dõi queue backlog/oldest age về ngưỡng, retry storm kết thúc và DB latency hồi phục.
2. Xác nhận các giao dịch nghiệp vụ tồn đọng đã được xử lý hoặc đưa vào quy trình đối soát.
3. Giảm replica/node theo từng đợt, giữ readiness và PodDisruptionBudget, chú ý long-running requests.
4. So chi phí thực tế với ngân sách và loại bỏ warm resource không còn cần.
5. Phân tích `T_scale_ready`, số lần HPA chạm max, thời gian pod Pending, đỉnh RPS và các sự cố.
6. Cập nhật benchmark, topology, quota/runbook và action items cho sự kiện tiếp theo.

## 15. Chi phí: headroom bao nhiêu là hợp lý?

Giữ warm capacity có chi phí ngay cả khi không dùng. Nhưng tiết kiệm bằng cách scale xuống cực thấp có thể tăng thời gian hồi phục và mất giao dịch trong spike.

Ví dụ:

- 10 pod Ready vào ngày thường cho phép đáp ứng khoảng 780 RPS theo mô hình minh họa.
- Giữ sẵn 20 pod trước sự kiện làm tăng mức compute đã cấp, nhưng có khả năng phục vụ 1.560 RPS ngay khi burst xảy ra.
- Giữ sẵn 30 pod phân 3 AZ giúp tiếp tục phục vụ khoảng 1.560 RPS sau khi mất một AZ trong giả định, nhưng có thể làm compute baseline lớn hơn đáng kể.

**Chi phí thực tế phụ thuộc số node và cách tính phí, không tuyến tính đúng theo số pod.** Nếu cluster đã có node nhàn rỗi, tăng replica chưa chắc tạo thêm bill ECS; ngược lại khi hết allocatable, node mới làm tăng chi phí dù chỉ thêm một pod. Ngoài compute, còn chi phí ALB, RDS/Tair tier, CloudMonitor/ARMS/SLS, network/NAT, ACR image traffic, snapshot/DR và nhân sự vận hành.

Một mô hình quyết định:

```text
total_expected_cost =
  warm_capacity_cost
  + scaling_and_observability_cost
  + expected_loss_from_SLO_violation
  + operational_risk_cost
```

Các thành phần “expected loss” cần được doanh nghiệp ước lượng theo dữ liệu thật, không có bảng giá chuẩn cho tổn thất. Chọn warm headroom theo **giá trị giao dịch và error budget**, không chỉ theo CPU trung bình.

### 15.1. Dự phòng theo thời điểm

Một phương án thường có hiệu quả hơn việc luôn giữ 30 pod là:

- Ngày thường giữ 10–12 pod Ready và node pool có khoảng warm spare phù hợp.
- Trước sự kiện có lịch, pre-scale lên 20 pod Ready.
- Khi cần chịu mất AZ trong flash sale, cân nhắc nâng 30 pod và phân tán đa AZ theo rủi ro và ngân sách.
- Sau sự kiện, scale xuống có kiểm soát sau khi backlog và dependency đã trở lại bình thường.

Không coi đây là một configuration template áp dụng nguyên xi. Nếu tải bùng nổ không dự đoán được hoặc nghiệp vụ bắt buộc duy trì SLO sau mất AZ liên tục 24/7, mức dự phòng thường trực có thể cần lớn hơn.

## 16. Bài thực hành: xây capacity plan cho flash sale

**Mục tiêu lab:** định lượng headroom và thời gian scale-out của `order-api`, tìm nút cổ chai ngoài ACK, xác định kế hoạch chịu peak và một failure mode, rồi trình bày chi phí/đánh đổi.

### Phần A — Baseline và benchmark

1. Xác định môi trường ACK lab, cấu hình pod, node, region/AZ, ALB, RDS và cache; dùng dữ liệu thử không có PII.
2. Đặt SLO lab: 5xx dưới 1%, p95 dưới 400 ms; ghi rõ endpoint và request mix.
3. Tạo tải lần lượt 300, 600, 900 và 1.200 RPS với công cụ được phê duyệt; chỉ nâng tới mức môi trường được phép.
4. Ghi theo mỗi bậc: RPS được phục vụ, p95/5xx, CPU/RAM/GC, connections, DB query, queue age.
5. Xác định throughput/pod tại **điểm trước khi vi phạm SLO** và biên an toàn.

### Phần B — Thử autoscaling

1. Áp HPA có `minReplicas` và `maxReplicas` hợp lý trên lab, kiểm tra Metrics API.
2. Giảm replica về mức baseline đã phê duyệt rồi chạy spike test có giới hạn; đo thời điểm spike, HPA đổi desired, pod Ready, node Ready và request thực được phục vụ.
3. Quan sát Pending pods, node scaling activities, ACR pull latency, readiness và `T_scale_ready` thực tế.
4. Tính phần request **vượt năng lực an toàn trước khi scale hoàn tất**; xác định cần thêm warm pod hoặc queue/rate limiting.
5. Thử pre-scale trước spike, lặp lại cùng profile tải để so mức lỗi/latency và chi phí.

### Phần C — Kiểm tra tầng phụ thuộc

- Giả định HPA tăng pod từ 10 tới 30, tính tổng potential DB connections với pool 20 và pool 8.
- Dùng RDS test đo ngưỡng connection và p95 query; không cố tình làm nghẽn production.
- Quan sát cache hit/miss khi tăng tải; thử cache-warming hoặc TTL jitter trên lab.
- Dùng queue lab có quota/dung lượng an toàn để đo backlog growth và latency tác vụ.
- Thử một phương án load shedding hoặc rate limiting và kiểm tra hành vi HTTP/UX.

### Phần D — Failure scenario

Thiết kế mô hình mất một AZ và tính số pod còn lại với cách phân bố thực tế. Nếu không có cluster multi-AZ có thể cô lập an toàn, thực hiện **tabletop simulation** thay vì phá node/AZ thật. Xác định những dependency còn single-AZ, thời gian cần để ACK tạo node thay thế, mức tải tối đa sống sót và cơ chế degrade.

### Phần E — Báo cáo kết quả

```text
SERVICE_NAME:                 CLOUD_PROVIDERS_ALIBABA
Lesson:                       Capacity headroom và tải tăng đột biến
Region/AZ / cluster:          <ACK/ECS, zones>
Workload / request mix:       <order-api endpoints>
SLO:                          <5xx, p95, queue age>
Normal RPS / peak RPS:        <... / ...>
Measured safe RPS per pod:    <...>
Warm pods / nodes:            <...>
Target peak pods/nodes:       <...>
Failure reserve:              <AZ loss or node loss>
Headroom in RPS and %:        <...; ghi mẫu số>
HPA min/max/metrics:          <...>
Time spike -> first new Ready:<... seconds>
Time spike -> full capacity:  <... seconds>
Pod/node Pending reasons:     <...>
RDS/Redis/queue bottlenecks:  <...>
ALB/network/quota checks:     <...>
Mitigation & backpressure:    <...>
Cost baseline / prewarm:      <ước tính và billing mode>
Acceptance / residual risk:   <PASS/PARTIAL/FAIL, lý do>
Owner / review / next drill:  <...>
```

### Tiêu chí nghiệm thu

- SLO và throughput của pod được **đo**, không chỉ suy ra từ CPU hoặc giấy tờ instance.
- Có công thức và số liệu headroom, replica cần cho peak, thời gian scale-out hoàn tất.
- HPA và node scaling được phân biệt; kiểm tra quota, IP và pending pod.
- Có kiểm tra RDS/caching/queue để biết bottleneck **toàn hệ thống**, không chỉ ứng dụng.
- Có kịch bản pre-scale và hậu quả nếu spike tới trước autoscaler.
- Có mục tiêu khi mất AZ/node, hoặc ghi rõ không thể đảm bảo failure reserve với thiết kế hiện tại.
- Có phương án giảm tải an toàn và ước tính chi phí/giới hạn còn lại.

## 17. Sai lầm thường gặp

1. **Lấy CPU 50% làm bằng chứng còn gấp đôi throughput:** hệ thống có thể nghẽn DB hoặc I/O.
2. **Tính throughput pod khi đã vi phạm p95/SLO:** làm phóng đại capacity an toàn.
3. **Giữ minReplicas quá thấp:** pod mới chưa Ready khi spike đã đến.
4. **Cho rằng HPA luôn tạo pod được:** có thể thiếu node, IP, quota, zone capacity.
5. **Đặt maxReplicas cao hơn giới hạn RDS:** DB connection pool/IOPS nghẽn và lỗi tăng.
6. **Dựa vào node total RAM thay vì allocatable:** bỏ qua tài nguyên kubelet, OS, system daemons.
7. **Dùng một AZ hoặc một loại ECS instance:** khó provision khi AZ thiếu inventory hoặc gặp sự cố.
8. **Đặt nhiều autoscaling controllers cùng sửa replicas:** oscillation và khó kiểm toán.
9. **Chỉ theo dõi số instance đã tạo:** chưa xác minh app Ready và healthy target sau scaling.
10. **Không test burst nhanh:** ramp test chậm có thể che 3 phút đầu thiếu capacity.
11. **Dùng queue vô hạn:** backlog tích lũy làm thời gian phục vụ vượt SLO.
12. **Retry ngay lập tức khi lỗi:** tạo retry storm và kéo dài outage.
13. **Không dự trù HA/failure reserve:** đủ peak khi mọi AZ khỏe nhưng mất AZ là quá tải.
14. **Scale-in sớm khi traffic vừa giảm:** queue/worker còn backlog và request dài chưa hoàn thành.
15. **Không kiểm soát chi phí prewarm:** giữ node/pod không dùng lâu sau sự kiện.
16. **Không phân biệt RPS với business transaction:** retry có thể tăng attempts trong khi order thực tế không tăng.

## 18. Câu hỏi tự kiểm tra

1. Capacity đo ở 100% CPU và capacity đo tại SLO p95 400 ms khác nhau như thế nào?
2. Với năng lực an toàn 780 RPS, demand 600 RPS, headroom theo công suất và theo demand lần lượt bằng bao nhiêu?
3. Một pod được quy hoạch 78 RPS an toàn, peak 1.500 RPS cần bao nhiêu pod Ready nếu bỏ qua failure reserve?
4. Nếu 30 pod chia đều 3 AZ, mất một AZ còn bao nhiêu pod? Năng lực còn lại trong ví dụ là bao nhiêu?
5. Vì sao HPA tăng desiredReplicas nhưng pod vẫn Pending? Những tầng nào cần kiểm tra?
6. HPA CPU target 65% được tính theo `resources.requests.cpu` hay `limits.cpu`?
7. Nếu spike tới trong 20 giây còn `T_scale_ready` là 4 phút, những biện pháp nào giúp hấp thụ giai đoạn đầu?
8. Vì sao tăng pod từ 10 lên 30 có thể làm RDS cạn connection?
9. Scheduled scaling trước flash sale có thay thế được reactive HPA không? Cần bảo vệ khi sự kiện đến sớm hoặc kéo dài thế nào?
10. Vì sao chỉ đếm pod giữa 3 AZ chưa đủ chứng minh chịu được mất một AZ?
11. ALB, NAT, OSS, cache, queue và payment API có những hạn chế nào khi RPS tăng?
12. Queue có thể chứa 18.000 task trống, incoming vượt processing 300 task/s. Bao lâu backlog đầy nếu điều kiện không đổi?
13. Khi HTTP 5xx và p95 tăng nhưng CPU thấp, nên tìm nút cổ chai ở đâu?
14. Load shedding theo 429/503 và circuit breaker có vai trò gì khi autoscaler chưa đủ nhanh?
15. Bạn sẽ cân đối chi phí warm capacity với expected loss do vi phạm SLO như thế nào?

## 19. Tài liệu tham khảo

Các tài liệu kỹ thuật dưới đây hỗ trợ đối chiếu cơ chế hiện hành theo phiên bản cluster, region, edition và billing mode. Những con số RPS, CPU target, số pod và SLO trong bài là **giả định bài học**, không phải giới hạn hay cấu hình mặc định được Alibaba Cloud cam kết.

- [Alibaba Cloud ACK — Auto scaling overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-overview/): workload scaling và node scaling.
- [Alibaba Cloud ACK — Using HPA](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/horizontal-pod-autoscaling): metric, ngưỡng và quản lý HPA.
- [Alibaba Cloud ACK — Overview of node scaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/overview-of-node-scaling/): node auto scaling/node instant scaling và phạm vi sử dụng.
- [Alibaba Cloud ACK — Node scaling FAQs](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-node-auto-scaling): Pending pods, allocatable, instance type, quota.
- [Alibaba Cloud Auto Scaling — Scaling activities](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview): luồng tăng/giảm ECS và trạng thái hoạt động.
- [Alibaba Cloud Auto Scaling — Cooldown period](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/cooldown-period): phạm vi của cooldown với event-triggered scaling.
- [Alibaba Cloud Auto Scaling — Create ECS scaling groups](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-an-ecs-scaling-group): min/max, VPC/vSwitch, multi-AZ và scaling config.
- [Alibaba Cloud ALB — Auto Scaling backend servers](https://www.alibabacloud.com/help/en/slb/application-load-balancer/use-a-scaling-group-to-scale-an-alb-instance): kết hợp ALB với ECS Auto Scaling.
- [Alibaba Cloud RDS — Usage limits](https://www.alibabacloud.com/help/en/rds/product-overview/limits-1): CPU, memory, IOPS, storage và số kết nối.
- [Alibaba Cloud RDS — Scaling options](https://www.alibabacloud.com/help/en/rds/support/how-do-i-scale-an-apsaradb-rds-instance): điều kiện thay đổi specification và autoscaling theo engine.
- [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): thuật toán và hành vi scale.
- [Kubernetes — Resource management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests, limits, scheduling và allocatable.
- [Alibaba Cloud CloudMonitor](https://www.alibabacloud.com/help/en/cloudmonitor/), [ARMS](https://www.alibabacloud.com/help/en/arms/) và [SLS](https://www.alibabacloud.com/help/en/sls/): metrics/alerts, application traces và logs.

**Điểm cần ghi nhớ:** capacity headroom không chỉ là một phần trăm CPU còn trống. Thiết kế chịu tải tăng đột biến trên Alibaba Cloud phải bắt đầu từ **throughput đo tại SLO**, tính **warm capacity và thời gian scale-out**, kiểm tra **ACK/ECS/ALB/RDS/network/quota**, phân bổ **failure reserve theo AZ**, sử dụng pre-scaling khi biết lịch và triển khai **backpressure/load shedding** khi demand vượt năng lực an toàn. Chỉ coi kế hoạch đạt khi load test và failure drill chứng minh hệ thống phục vụ đúng nghiệp vụ với chi phí được chấp nhận.
