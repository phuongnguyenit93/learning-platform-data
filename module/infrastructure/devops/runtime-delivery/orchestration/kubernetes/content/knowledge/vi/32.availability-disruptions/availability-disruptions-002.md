# Bố trí nhiều bản sao và phân tán giữa node hoặc vùng sẵn sàng

> **Chương:** Khả dụng và gián đoạn
>
> **Phạm vi:** Thiết kế và vận hành workload Kubernetes có nhiều Pod replica trên các node và vùng sẵn sàng (availability zone). Bài học kết nối Deployment, scheduler, Service/EndpointSlice, topology, PodDisruptionBudget, autoscaling, lưu trữ và quan sát hệ thống để duy trì trạng thái mong muốn khi bảo trì hoặc gặp sự cố hạ tầng.

## 1. Tại sao nhiều replica vẫn có thể gây gián đoạn?

Giả sử dịch vụ **checkout-api** có ba Pod ở trạng thái **Running** và **Ready**. Deployment báo số replica khả dụng đúng bằng mong muốn. Điều đó chưa đủ chứng minh dịch vụ có khả năng chịu lỗi:

- Nếu cả ba Pod cùng nằm trên một **node**, node này tắt hoặc bị mất kết nối sẽ làm mất cả ba backend.
- Nếu ba Pod nằm trên ba node nhưng các node ở cùng một **availability zone**, sự cố mạng hoặc nguồn điện của zone có thể làm mất toàn bộ backend.
- Nếu Pod đã trải trên nhiều zone nhưng **database, bộ lưu trữ, DNS, ingress hoặc đường egress** vẫn có một điểm lỗi chung, người dùng vẫn có thể bị gián đoạn.
- Nếu Pod phân tán đúng nhưng **khả năng xử lý còn lại** không đủ khi một zone mất, độ trễ và tỷ lệ lỗi vẫn tăng ngay cả khi Service vẫn còn endpoint Ready.

**High availability (HA)** không chỉ là một con số replica. Cần thiết kế đồng thời: **số bản sao + miền lỗi độc lập + năng lực còn lại + cơ chế chuyển lưu lượng + sự sẵn sàng của các phụ thuộc**.

### Nhìn qua các miền lỗi

~~~mermaid
flowchart TD
    U["Người dùng"] --> LB["Ingress / Gateway / Load Balancer"]
    LB --> S["Service checkout-api"]
    S --> A1["Zone A — Node A1 — Pod 1"]
    S --> A2["Zone A — Node A2 — Pod 2"]
    S --> B1["Zone B — Node B1 — Pod 3"]
    S --> B2["Zone B — Node B2 — Pod 4"]
    S --> C1["Zone C — Node C1 — Pod 5"]
    S --> C2["Zone C — Node C2 — Pod 6"]
    A1 --> DB[("Database / phụ thuộc")]
    B1 --> DB
    C1 --> DB
~~~

Sơ đồ minh họa **6 Pod trên 3 zone, 2 Pod/zone**, mỗi Pod ở node khác nhau. Đây là mục tiêu bố trí khi cluster có đủ node, nhãn topology, quyền scheduling và tài nguyên; chỉ đặt **replicas: 6** không tự tạo ra kết quả này.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **node failure**, **zone failure**, bảo trì có kế hoạch và lỗi của dependency.
2. Chọn số replica theo khả năng chịu lỗi **N−1 node/zone** và nhu cầu lưu lượng.
3. Cấu hình **topologySpreadConstraints**, **podAntiAffinity** và các điều kiện scheduling liên quan.
4. Phối hợp **Deployment rolling update**, **readiness**, **PodDisruptionBudget (PDB)** và autoscaling.
5. Kiểm chứng phân bố, điều tra Pod **Pending**, xử lý khi zone mất và xác nhận SLI của dịch vụ phục hồi.

## 2. Miền lỗi (failure domain) và điều kiện thật sự độc lập

**Failure domain** là phạm vi mà một sự cố có thể làm nhiều thành phần cùng mất khả dụng. Những miền lỗi thường gặp:

| Miền lỗi | Ví dụ sự cố | Cách giảm rủi ro |
| --- | --- | --- |
| **Container/Pod** | Process crash, OOMKilled, Pod bị thay thế | Nhiều replica, readiness/liveness phù hợp, Deployment tự tạo lại Pod |
| **Node** | Host reboot, disk/node pressure, kubelet hoặc NIC lỗi | Replica trải nhiều node, đủ node dự phòng, scheduler và cluster autoscaler |
| **Rack / failure group** | Mất switch hoặc nguồn điện chung | Nhãn topology theo rack/failure group nếu nền tảng cung cấp |
| **Availability zone** | Mất kết nối hoặc dịch vụ hạ tầng của một zone | Replica trải nhiều zone, route/ingress và capacity ở zone còn lại |
| **Region** | Sự cố diện rộng trong region | Kiến trúc nhiều region với dữ liệu, traffic failover và cơ chế vận hành riêng |
| **Phụ thuộc dùng chung** | Một DB primary, DNS hay egress gateway gặp lỗi | Thiết kế HA tương ứng cho dependency và đường mạng |

**Node** và **zone** là hai tầng khác nhau: ba node trong cùng zone chịu lỗi node tốt hơn một node, nhưng không đủ chống một lần mất cả zone. Một cluster có ba zone nhưng chỉ có **một node thật sự schedulable** trong mỗi zone cũng có thể không đáp ứng được phương án rollout có **maxSurge** hoặc số replica mong muốn khi một node mất.

Nhãn node chuẩn thường dùng:

- **kubernetes.io/hostname**: phân bố giữa các hostname/node theo topology label.
- **topology.kubernetes.io/zone**: phân bố giữa các availability zone.
- **topology.kubernetes.io/region**: phân bố giữa các region khi có hạ tầng phù hợp.

Các nhãn trên phải **tồn tại, đúng và được quản lý nhất quán**. Không tự gắn nhãn zone giả trên các node thực sự cùng miền lỗi chỉ để khiến scheduler cho phép đặt Pod.

### Trạng thái mong muốn khác với phân bố thực tế

Deployment duy trì số replica mong muốn thông qua ReplicaSet và các controller. **Scheduler quyết định nơi đặt Pod mới** dựa trên điều kiện hiện tại, nhưng không liên tục di chuyển Pod đang chạy chỉ vì topology không cân bằng sau khi một node hoặc zone trở lại. Các Pod có thể tiếp tục nằm lệch cho đến đợt tạo/thay thế Pod tiếp theo hoặc khi có cơ chế tái cân bằng được vận hành có chủ đích.

Vì thế, cần giám sát cả:

- **Desired / updated / ready / available replicas** của Deployment.
- **Số Pod Ready trên mỗi node/zone**, bao gồm phân bố sau rollout, failover, scale-up hoặc scale-down.
- **SLI phía người dùng**: success/error rate, latency và khả năng hoàn tất hành trình quan trọng.
- **Năng lực còn lại**: node allocatable, CPU/memory requests, HPA, cluster autoscaler và ngưỡng quá tải.

## 3. Các chiến lược phân bố replica

Kubernetes cung cấp hai cơ chế phổ biến: **topology spread constraints** và **inter-Pod anti-affinity**. Chúng có mục tiêu gần nhau nhưng biểu đạt điều kiện khác nhau.

| Cơ chế | Ý nghĩa | Phù hợp khi |
| --- | --- | --- |
| **topologySpreadConstraints** | Cân bằng số Pod có cùng selector giữa các miền topology (node/zone) theo **maxSkew** | Muốn 6 replica trải đều 3 zone hoặc nhiều node |
| **podAntiAffinity: preferred...** | Ưu tiên đặt xa các Pod có nhãn chọn, có thể chấp nhận cùng miền nếu cần | Muốn phân tán nhưng ưu tiên duy trì khả năng schedule |
| **podAntiAffinity: required...** | Không đặt Pod mới trên miền có Pod khớp selector | Muốn **không cùng node** một cách nghiêm ngặt, sẵn sàng chấp nhận Pending |
| **nodeAffinity / nodeSelector** | Chọn nhóm node đủ điều kiện; có thể theo zone, loại node hoặc phần cứng | Ràng buộc nơi Pod được phép chạy |
| **taints / tolerations** | Loại/cho phép Pod chạy trên một nhóm node | Cô lập node chuyên dụng hoặc quản lý drain/maintenance |

### 3.1. Topology spread: cân bằng theo số lượng

Ví dụ Deployment có sáu Pod và cluster có **ba zone đủ điều kiện**. Nếu muốn khoảng cách số Pod giữa zone nhiều nhất và ít nhất không quá một, cấu hình:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: checkout-api
~~~

**Cách hiểu các field:**

- **topologyKey**: nhãn node dùng xác định một miền; mọi node đủ điều kiện cần có nhãn chính xác.
- **labelSelector**: chọn **các Pod cần được tính vào phép cân bằng**; phải khớp nhãn Pod của chính workload. Nếu selector sai, scheduler không thấy số lượng đúng.
- **maxSkew: 1**: giới hạn mức chênh lệch số Pod khớp selector giữa các miền đủ điều kiện theo cách scheduler tính toán.
- **whenUnsatisfiable: DoNotSchedule**: không đặt Pod mới nếu việc đặt vi phạm constraint.
- **whenUnsatisfiable: ScheduleAnyway**: vẫn cho phép đặt khi không thể đạt cân bằng, nhưng scheduler ưu tiên những phương án giúp giảm skew.

Với **6 Pod và 3 zone schedulable, đủ capacity**, mục tiêu tự nhiên là **2–2–2**. Nếu chỉ có hai zone đang đủ điều kiện, không được suy ra ràng buộc tự động bảo đảm hiện diện tại zone thứ ba. Các khái niệm **eligible domain**, taint, node affinity, node label và phiên bản Kubernetes ảnh hưởng phép tính; nên kiểm tra kết quả Pod thực tế.

Khi yêu cầu phải có đủ một số lượng miền nhất định, một số phiên bản Kubernetes hỗ trợ **minDomains** cùng **DoNotSchedule**. Tuy nhiên ràng buộc này có thể khiến Pod **Pending trong lúc zone hỏng**, thay vì khôi phục lên zone còn lại. Chỉ dùng sau khi xác định rõ mục tiêu là **duy trì phân tán tối thiểu** hay **khôi phục nhanh bằng capacity dự phòng**.

### 3.2. Phân tán giữa node bằng constraint riêng

Có thể thêm constraint thứ hai với **kubernetes.io/hostname**:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: checkout-api
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app: checkout-api
~~~

Hai constraint cùng áp dụng khi scheduler xét vị trí đặt Pod. Bản minh họa này **giữ ràng buộc zone chặt**, còn **ưu tiên trải Pod giữa node** nhưng vẫn cho phép đặt nhiều Pod trên một node nếu cần để không kẹt capacity. Không nên quảng bá cấu hình trên là bảo đảm một Pod duy nhất trên mỗi node.

**Lưu ý quan trọng:** topology spread cân bằng giữa các miền **hiện đủ điều kiện**, không tương đương điều kiện “mỗi node tối đa một Pod”. Nếu một cluster chỉ có một node đủ điều kiện, chỉ dùng maxSkew không tự bảo đảm rằng Pod phải có mặt trên nhiều node.

### 3.3. Pod anti-affinity: một replica trên một node

Khi quy tắc nghiệp vụ yêu cầu không đặt hai replica của cùng dịch vụ trên một node, có thể dùng anti-affinity cứng:

~~~yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: checkout-api
        topologyKey: kubernetes.io/hostname
~~~

Cấu hình này yêu cầu **Pod mới không được đặt lên node đã có một Pod khớp selector**, trong phạm vi scheduler đánh giá. Hệ quả:

- Với **3 replica**, cần ít nhất **3 node đủ điều kiện** (và còn đủ CPU/memory/IP/volume).
- Nếu HPA tăng lên **4 replica** khi chỉ có 3 node phù hợp, Pod thứ tư sẽ **Pending** cho tới khi có node mới phù hợp hoặc cấu hình thay đổi.
- Trong rollout, nếu muốn tạo **Pod surge trước khi xóa Pod cũ**, có thể cần một node bổ sung tạm thời. Không tính capacity surge sẽ khiến rollout kẹt.
- **IgnoredDuringExecution** nghĩa là thay đổi topology/label sau khi Pod đã chạy không tự động làm scheduler đuổi hoặc sắp xếp lại các Pod hiện hữu.

Anti-affinity cứng theo **zone** với nhiều replica thường không phù hợp nếu muốn hơn một Pod mỗi zone: nó có thể giới hạn tối đa một Pod khớp selector trong mỗi zone. Dùng topology spread để biểu diễn phân bố **2–2–2** rõ hơn.

### Chọn ràng buộc cứng hay mềm?

Không có một quy tắc áp dụng cho mọi hệ thống:

- **Ràng buộc cứng** phù hợp khi cùng failure domain là rủi ro không thể chấp nhận và có đủ node/zone/capacity. Đổi lại có thể làm tăng Pod Pending hoặc kẹt rollout khi hạ tầng suy giảm.
- **Ràng buộc mềm** phù hợp khi cần tiếp tục phục vụ trên những node còn lại trong tình huống khẩn cấp, đồng thời chấp nhận phân bố tạm thời kém hơn.
- Nhiều hệ thống kết hợp **zone spread chặt hơn** và **node spread mềm**, hoặc ưu tiên zone/node mềm cùng với capacity dự phòng. Cần thử tình huống mất node/zone để kiểm chứng lựa chọn.

## 4. Ví dụ thiết kế: Deployment sáu replica trên ba zone

Giả sử **checkout-api** cần chạy trên ba zone A/B/C. Cluster có ít nhất hai node đủ điều kiện mỗi zone, node có nhãn topology chính xác và còn capacity cho Pod cũng như cho rollout.

Tài liệu cấu hình sau minh họa cách phối hợp **replicas**, **topologySpreadConstraints**, **RollingUpdate**, **readiness** và **resource requests**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: shop
  labels:
    app: checkout-api
spec:
  replicas: 6
  minReadySeconds: 10
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 40
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: checkout-api
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: checkout-api
      containers:
        - name: checkout-api
          image: registry.example.org/checkout-api:v1.2.3
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "300m"
              memory: "256Mi"
            limits:
              memory: "768Mi"
          startupProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 5
            failureThreshold: 12
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: checkout-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

**Đây là cấu hình minh họa**, không phải manifest có thể áp dụng nguyên trạng: registry và endpoint probe là ví dụ, cần thay bằng image đã kiểm thử và đường health check thực của ứng dụng. Pin image bằng digest trong môi trường production và áp dụng qua hệ thống quản lý cấu hình/GitOps của tổ chức.

**Ý nghĩa vận hành:**

- **replicas: 6** là số Pod mong muốn. Nếu một Pod mất, ReplicaSet tạo Pod thay thế; việc có node phù hợp để đặt Pod mới phụ thuộc scheduler.
- **topologySpreadConstraints** cố gắng giữ Pod cân bằng theo zone và node. Với ba zone đủ điều kiện, các Pod mới có thể được sắp xếp hướng tới tỷ lệ **2–2–2**.
- **maxSurge: 1** cho phép Deployment tạo thêm một Pod trong lúc cập nhật; **maxUnavailable: 1** cho phép thiếu tối đa một Pod theo tính toán khả dụng của rollout. Điều đó cần có tài nguyên bổ sung và không tự bảo đảm đủ throughput khi một zone khác cũng đang lỗi.
- **readinessProbe** quyết định Pod có sẵn sàng phục vụ qua Service hay không; Pod Running nhưng chưa Ready thường không được đưa vào các endpoint phục vụ lưu lượng thông thường.
- **startupProbe** cho phép ứng dụng có thời gian khởi động trước khi liveness/readiness có hiệu lực theo cơ chế probe; **livenessProbe** chỉ nên phản ánh tình trạng cần restart, tránh restart hàng loạt khi dependency tạm chậm.
- **minReadySeconds: 10** yêu cầu Pod mới duy trì Ready đủ thời gian trước khi được tính là Available trong Deployment.
- **terminationGracePeriodSeconds** tạo khoảng thời gian để process xử lý SIGTERM và ngừng phục vụ có trật tự. Ứng dụng cần tự hỗ trợ drain kết nối, dừng nhận request mới và hoàn tất request đang xử lý trong giới hạn thời gian.

Không thể coi **6 Pod** là **6 đơn vị năng lực** nếu mỗi Pod có cấu hình, nhiệt độ tải, dependency hoặc độ trễ zone khác nhau. Hãy đo throughput an toàn và xác định vùng dự phòng bằng load test.

## 5. Tính capacity khi một node hoặc cả zone biến mất

Đối với workload không có trạng thái cục bộ, số replica cần thiết được xác định từ **tải phải phục vụ sau một lần lỗi**, không chỉ từ tải khi cluster khỏe.

Giả sử:

- Ứng dụng cần phục vụ **600 request/giây** ở thời điểm tải mục tiêu.
- Mỗi Pod đã được kiểm thử và có thể xử lý ổn định **100 request/giây** tại mức latency/SLO cho phép.
- Cluster có **3 zone** và mục tiêu là vẫn phục vụ được tải trên nếu mất **bất kỳ một zone**.

Khi mất một zone trong ba zone và phân bố cân bằng, còn lại khoảng **2/3 số replica**.

~~~text
Số Pod tối thiểu còn hoạt động = ceil(600 / 100) = 6
Với 3 zone phân bố đều, sau mất 1 zone còn 2/3 tổng số Pod
Tổng Pod dự kiến trước sự cố >= ceil(6 / (2/3)) = 9
Phân bố mục tiêu = 3 Pod/zone, còn 6 Pod khi mất 1 zone
~~~

Đây là **mô hình năng lực đơn giản**: chỉ đúng khi các Pod có hiệu suất tương đương, lưu lượng được chuyển tới zone còn lại, dependency vẫn đủ khả năng đáp ứng và có headroom cho tác động phụ như retry, connection warm-up hoặc mất cache.

| Cấu hình | Bình thường | Mất một zone | Với tải mục tiêu 600 RPS |
| --- | --- | --- | --- |
| **3 Pod / 3 zone** | 1–1–1 | Còn 2 Pod | Chỉ khoảng 200 RPS; không đạt |
| **6 Pod / 3 zone** | 2–2–2 | Còn 4 Pod | Chỉ khoảng 400 RPS; không đạt |
| **9 Pod / 3 zone** | 3–3–3 | Còn 6 Pod | Về lý thuyết đạt 600 RPS ở ngưỡng tối đa đã kiểm thử |
| **12 Pod / 3 zone** | 4–4–4 | Còn 8 Pod | Có thêm dự phòng hơn nếu mỗi Pod chịu 100 RPS |

Thực tế nên có biên an toàn vì 600 RPS đúng bằng giới hạn kiểm thử của sáu Pod không có nhiều dư địa cho biến động. Cũng cần xem liệu **node ở hai zone còn lại có đủ CPU, memory, Pod IP, ENI, volume và quota** cho việc tạo Pod thay thế hay không. Nếu công suất tăng lên chỉ sau khi Cluster Autoscaler thêm node, thời gian scale-up có thể dài hơn ngưỡng khôi phục cho phép.

### Hai loại capacity phải tách

1. **Capacity phục vụ ngay:** số Pod **đang Ready** ở zone còn lại và đủ năng lực xử lý, không cần đợi Pod mới.
2. **Capacity khôi phục:** khả năng scheduler tạo thêm Pod trên node sẵn có hoặc sau khi node autoscaler bổ sung node; cần thời gian pull image, startup, readiness và warm-up.

Một kế hoạch chịu lỗi zone đáng tin cậy cần xác định rõ **RTO/SLO**: có được phép suy giảm ngắn trong lúc tự mở rộng hay phải duy trì yêu cầu người dùng ngay sau sự cố?

## 6. PodDisruptionBudget và khả dụng khi bảo trì

**PodDisruptionBudget (PDB)** đặt ngân sách cho các **voluntary disruption** mà luồng **Eviction API** phải tôn trọng, như drain node theo quy trình thông thường. PDB giúp ngăn bảo trì đồng thời làm giảm quá nhiều replica khỏe mạnh. Nó **không** tạo Pod mới, không thay thế requests/limits, không bảo đảm topology và không chặn được mọi loại gián đoạn.

Ví dụ cho Deployment **checkout-api** sáu replica, muốn có ít nhất năm Pod khỏe trong quá trình eviction được kiểm soát:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api
  namespace: shop
spec:
  minAvailable: 5
  selector:
    matchLabels:
      app: checkout-api
~~~

Với **6 Pod khỏe** đang được PDB tính là đáp ứng điều kiện, budget thường cho phép **1 lần eviction** ở thời điểm đó. Sau eviction, quá trình bảo trì có thể phải đợi Pod thay thế trở thành Ready trước khi tiếp tục. Nếu đã thiếu một Pod khỏe, số eviction được phép có thể bằng 0 và việc drain bị chặn.

**Các giới hạn phải nhớ:**

- PDB **không ngăn node chết bất ngờ**, mất zone, lỗi phần cứng hoặc network partition; đó là **involuntary disruption**.
- PDB **không phải cơ chế kiểm soát giới hạn unavailable của Deployment rolling update**. Deployment có chính sách rollout riêng; việc scale down hoặc xóa Pod trực tiếp có thể không bị PDB ngăn như Eviction API.
- PDB quá chặt có thể khiến **drain hoặc cluster autoscaler không thể giải phóng node**, đặc biệt khi anti-affinity cứng và thiếu capacity.
- PDB không bảo đảm rằng năm Pod còn lại nằm ở **năm node** hay **nhiều zone**; topology phải được giải quyết riêng.
- Kiểm tra selector để tránh PDB chọn nhầm workload hoặc không chọn Pod nào. PDB cần kiểm soát **đúng tập replica**.

Có thể dùng **maxUnavailable** thay cho **minAvailable** tùy chính sách. Tránh thiết kế PDB dựa vào tỷ lệ phần trăm mà không tính toán cách làm tròn cho workload có ít replica; cần xác nhận **disruptionsAllowed** thực tế.

~~~bash
kubectl -n shop get poddisruptionbudgets
kubectl -n shop describe poddisruptionbudget checkout-api
kubectl -n shop get pods -l app=checkout-api -o wide
~~~

**Bảo trì node:** chỉ thực hiện drain trên node thật khi được phân quyền và đã biết mọi workload bị ảnh hưởng. Lệnh drain có thể tác động tới nhiều ứng dụng và bị PDB chặn; không coi drain là một phép thử vô hại trong production.

## 7. Rolling update, readiness và chuyển lưu lượng khi Pod mất

Replica phân tán đúng vẫn có thể gián đoạn nếu Pod mới nhận traffic quá sớm hoặc Pod cũ bị dừng trước khi hoàn tất request đang xử lý.

### Chuỗi lifecycle cần chú ý

~~~mermaid
flowchart LR
    A["Deployment tạo Pod mới"] --> B["Scheduler chọn node/zone"]
    B --> C["Kubelet pull image và chạy container"]
    C --> D["Startup / readiness probe đạt"]
    D --> E["EndpointSlice nhận trạng thái endpoint"]
    E --> F["Service / LB có thể gửi traffic tới Pod Ready"]
    F --> G["Pod cũ bắt đầu termination"]
    G --> H["Endpoint được đánh dấu đang kết thúc"]
    H --> I["Ứng dụng drain và thoát trước grace period"]
~~~

Thực tế có độ trễ giữa thay đổi readiness/termination và việc các thành phần routing/proxy cập nhật danh sách endpoint. Kết nối đang tồn tại còn phụ thuộc HTTP keep-alive, WebSocket, gRPC, ingress hoặc service mesh. Vì vậy:

- **Readiness** nên phản ánh khả năng phục vụ request thực, tránh cho Pod nhận traffic trước khi ứng dụng warm-up xong.
- **Liveness** không nên dựa trực tiếp vào mọi dependency bên ngoài; dependency tạm chậm có thể gây restart hàng loạt.
- **Startup probe** hữu ích khi ứng dụng có cold start kéo dài.
- **Graceful shutdown** nên ngừng nhận request mới, hoàn tất việc đang xử lý và kiểm soát thời hạn dừng hợp lý.
- **RollingUpdate** cần maxSurge/maxUnavailable phù hợp và capacity để Pod mới thực sự được đặt lên node.
- Theo dõi **available replicas** và SLI trong suốt rollout; một rollout thành công về mặt trạng thái Kubernetes chưa chứng minh dịch vụ đạt latency/SLO.

Khi **node mất đột ngột**, Kubernetes không thể yêu cầu ứng dụng trên node đó đóng kết nối có trật tự. Client cần timeout, retry có giới hạn, circuit breaker và **idempotency** phù hợp. Retry không kiểm soát có thể gây **retry storm** và làm các Pod còn lại quá tải.

### Vai trò của Service và EndpointSlice

Khi Pod không Ready hoặc bị kết thúc, trạng thái endpoint thay đổi. Service/proxy sử dụng dữ liệu endpoint để định tuyến lưu lượng theo datapath cụ thể. Kiểm tra:

~~~bash
kubectl -n shop get svc checkout-api -o yaml
kubectl -n shop get endpointslice \
  -l kubernetes.io/service-name=checkout-api -o yaml
kubectl -n shop get pods -l app=checkout-api -o wide
kubectl -n shop rollout status deployment/checkout-api
~~~

Nếu DNS Service còn phân giải nhưng không còn endpoint Ready, lỗi client có thể là 503, refused hoặc timeout tùy ingress, proxy và CNI. Tìm bằng chứng từ **EndpointSlice** và observability trước khi kết luận lỗi DNS/network.

## 8. Autoscaling và bài toán khôi phục khi thiếu zone

**Horizontal Pod Autoscaler (HPA)** thay đổi replica count dựa trên metric phù hợp; **Cluster Autoscaler** hoặc cơ chế node autoscaler tương đương bổ sung node khi có Pod không thể schedule và có node group/cấu hình hỗ trợ.

Tổ hợp này hữu ích nhưng không tự bảo đảm HA:

| Thành phần | Giúp được gì | Không tự giải quyết được gì |
| --- | --- | --- |
| **HPA** | Tăng replica khi tải/metric vượt mục tiêu | Không bảo đảm node/zone còn đủ chỗ; không sửa dependency chết |
| **Node autoscaler** | Bổ sung node để đặt Pod Pending trong các giới hạn node group | Không bảo đảm kịp RTO; có thể thiếu quota/IP/node group ở zone còn lại |
| **Topology spread** | Hướng scheduler cân bằng Pod mới theo node/zone | Không chuyển Pod đang chạy để tái cân bằng ngay |
| **Pod anti-affinity** | Tránh đặt replica cùng miền lỗi theo quy tắc chọn | Có thể khiến HPA tạo Pod Pending dù còn CPU ở node hiện hữu |
| **PDB** | Hạn chế eviction tự nguyện qua API phù hợp | Không ngăn mất node/zone hoặc trực tiếp tăng replica |
| **Readiness + Service** | Chỉ nhận lưu lượng khi Pod được đánh giá sẵn sàng | Không tự bảo đảm throughput hoặc phân tán dependency |

### Tình huống zone hỏng

Với sáu replica phân bố **2–2–2**:

1. Zone B không hoạt động; hai Pod ở zone này không tiếp tục xử lý request.
2. Service/Gateway cần loại các endpoint không thể phục vụ trong thời gian phù hợp; trong giai đoạn phát hiện có thể phát sinh timeout.
3. Deployment quan sát Pod không khả dụng và thực hiện reconciliation theo cách controller có thể; **việc thay thế có thể phụ thuộc thời gian phát hiện/evict Pod ở node không liên lạc được**.
4. Scheduler xét các node và zone còn đủ điều kiện. Nếu thiếu capacity hoặc spread constraint quá chặt, Pod mới **Pending**.
5. Node autoscaler có thể bổ sung node ở zone còn lại nếu nhóm node, quota và topology hỗ trợ.
6. Ngay cả khi tạo được hai Pod thay thế, cần thời gian pull image, khởi động, đạt Ready, nạp cache và cân bằng traffic.

Nếu SLO yêu cầu **không suy giảm rõ rệt** khi zone hỏng, phải dự phòng năng lực phục vụ ở **các zone còn lại trước sự cố**. Chỉ trông chờ HPA phản ứng sau khi mất zone thường không đủ.

### Zone phục hồi không có nghĩa tự động phân bố lại ngay

Sau khi zone B trở lại, Deployment không tự di chuyển các Pod đang chạy ở A/C chỉ để đạt lại 2–2–2. Xác minh phân bố thực tế và lập kế hoạch **rebalancing** qua rollout có kiểm soát hoặc cơ chế chuyên dụng được quản lý. Cẩn thận với ảnh hưởng của PDB, requests, maxSurge và chính sách scheduling khi tái cân bằng.

## 9. Những điều kiện có thể làm chính sách phân tán thất bại

### 9.1. Node label và vùng không như kỳ vọng

~~~bash
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname
kubectl get nodes --show-labels
kubectl get nodes -o wide
~~~

So sánh node và nhãn với cấu trúc hạ tầng thực. Nếu một nhóm node thiếu **topology.kubernetes.io/zone**, nó có thể không tham gia phép tính spread như mong muốn. Node có thể chưa **Ready**, bị **cordon**, mang **taint NoSchedule** hoặc không đủ **allocatable**; phải kiểm tra cả những điều kiện đó.

### 9.2. Requests/limits và quota

Scheduler chủ yếu xét **requests**, không chỉ CPU/memory đang dùng trong snapshot. Một Pod với request 2 CPU có thể Pending khi dashboard hiện CPU usage thấp, vì node không còn đủ **unallocated requested CPU** hoặc có ràng buộc khác.

~~~bash
kubectl -n shop describe pod PENDING_POD
kubectl describe node NODE_NAME
kubectl -n shop get resourcequota,limitrange
kubectl -n shop get events --sort-by=.lastTimestamp
~~~

Sự kiện **FailedScheduling** có thể chỉ ra insufficient cpu/memory, không hợp topology spread, affinity mismatch, taint chưa toleration, giới hạn Pod IP, PVC hoặc quota. Một nguyên nhân thường gặp sau khi tăng replica là **hard anti-affinity yêu cầu node bổ sung**, trong khi node group không thể scale thêm.

### 9.3. Volume và scheduling của workload stateful

Các ví dụ trên tập trung vào stateless workload. Với Pod có **PersistentVolume (PV)**, điều kiện volume có thể khóa Pod vào một zone:

- Nhiều loại block volume cloud là **zonal**; PV có node affinity/topology ràng buộc zone.
- PVC dùng chế độ **ReadWriteOnce** không đương nhiên cho phép nhiều Pod chạy trên nhiều node gắn cùng một volume.
- **StorageClass volumeBindingMode: WaitForFirstConsumer** có thể giúp provision volume theo quyết định scheduling đầu tiên, nhưng không tự sao chép dữ liệu sang zone khác.
- **StatefulSet** cung cấp identity và volume riêng cho replica; khả dụng và quorum của database/queue phải dựa trên cơ chế replication, failover và consistency của ứng dụng.

Ba Pod database trên ba zone chưa đủ nếu dữ liệu chỉ tồn tại ở một volume trong một zone. Thiết kế HA cho storage phải tính **RPO/RTO, quorum, backup và thử failover**.

### 9.4. Ingress, DNS và dependency còn tập trung

Pod đã phân tán nhưng có thể vẫn phụ thuộc:

- Một ingress/gateway chỉ chạy trên một node/zone.
- Một NAT/egress gateway hoặc proxy tập trung vào zone đơn.
- Một database primary hoặc external API endpoint không có dự phòng.
- Một đường mạng giữa zone có latency hoặc chính sách NetworkPolicy hạn chế.
- DNS/Service discovery gặp lỗi khi nhiều client cùng retry.

Do đó cần phân tích **đường đi end-to-end** của request và các phụ thuộc dùng chung. Nếu ứng dụng giao tiếp xuyên zone nhiều, xem xét **độ trễ, chi phí traffic và khả năng định tuyến khi mất zone**. Tối ưu ưu tiên cùng zone không được làm mất đường failover sang zone khỏe.

## 10. Quy trình kiểm tra và xử lý sự cố phân bố replica

### Kiểm tra đầu tiên: đang có bao nhiêu bản sao và chúng nằm ở đâu?

~~~bash
kubectl -n shop get deployment checkout-api -o wide
kubectl -n shop get replicaset -l app=checkout-api
kubectl -n shop get pods -l app=checkout-api -o wide
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname
kubectl -n shop get pdb
kubectl -n shop get hpa
~~~

Dùng cột **NODE** từ lệnh get Pods ghép với nhãn **ZONE** của node để tạo bảng phân bố thật:

| Zone | Node | Số Pod Ready | Số Pod chưa Ready | Tài nguyên còn có thể cấp |
| --- | --- | --- | --- | --- |
| zone-a | node-a1, node-a2 | 2 | 0 | CPU/memory/IP |
| zone-b | node-b1, node-b2 | 2 | 0 | CPU/memory/IP |
| zone-c | node-c1, node-c2 | 2 | 0 | CPU/memory/IP |

Đây là **bảng mục tiêu minh họa**, không phải kết quả tự động từ các lệnh trên. Cần ghi thêm số Pod theo từng node nếu yêu cầu chống lỗi node, vì hai Pod trong cùng zone vẫn có thể cùng một node.

### Khi Pod Pending hoặc rollout đứng yên

~~~bash
kubectl -n shop describe deployment checkout-api
kubectl -n shop get pods -l app=checkout-api -o wide
kubectl -n shop describe pod PENDING_POD
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl -n shop get pdb checkout-api -o yaml
~~~

**Đọc sự kiện rồi mới hành động.** Các nguyên nhân khả dĩ:

| Dấu hiệu | Giả thuyết cần kiểm chứng | Hướng xử lý |
| --- | --- | --- |
| FailedScheduling vì topology spread | Không còn node/zone hợp lệ để thỏa maxSkew | Kiểm tra zone labels, eligible nodes, capacity; cân nhắc soft/hard theo mục tiêu |
| Pod anti-affinity conflict | Đã có một Pod khớp selector ở các node ứng viên | Bổ sung node hoặc nới ràng buộc có kiểm soát |
| Insufficient cpu/memory | Requests vượt tài nguyên schedulable | Điều chỉnh capacity/node pool hoặc sizing tài nguyên |
| Taint chưa toleration | Node còn chỗ nhưng Pod không được phép đặt | Kiểm tra nhóm node, toleration và mục đích cô lập |
| PVC node affinity conflict | Volume gắn hoặc được tạo tại zone khác | Phân tích PV/PVC, StorageClass và khả năng di chuyển dữ liệu |
| Rollout có Pod mới không Ready | Startup, readiness, dependency, image pull hoặc app lỗi | Kiểm tra Pod status, logs, events và probe; không chỉ tăng replicas |
| Drain bị PDB chặn | Không đủ Pod khỏe để cho phép eviction | Chờ phục hồi hoặc tăng capacity; không xóa force nếu chưa đánh giá tác động |

### Khi mất một node hoặc một zone

1. Xác nhận **ảnh hưởng dịch vụ** qua error rate, p95/p99 latency, throughput, synthetic probe và mức giao dịch thành công.
2. Xác nhận **Node Ready/NotReady**, Pod Ready và số endpoint mà Service đang phục vụ.
3. Kiểm tra **mất bao nhiêu replica trên mỗi failure domain** và tải hiện tại của zone còn lại.
4. Phân biệt **thiếu capacity**, **constraint không thỏa**, **thời gian node eviction**, **readiness không đạt** và **dependency bị mất**.
5. Chọn cách giảm tác động đã được phê duyệt: tăng capacity vùng còn lại, điều chỉnh chính sách scheduling có mục tiêu, khôi phục dependency hoặc rollback thay đổi gây lỗi.
6. Quan sát đến khi SLI hồi phục ổn định; sau khi zone trở lại, lên kế hoạch tái cân bằng nếu phân bố vẫn lệch.

**Không nên** xóa force hàng loạt các Pod đang nằm trên node không liên lạc được nếu chưa hiểu rủi ro split-brain và đặc điểm workload stateful. Với các ứng dụng ghi dữ liệu, hai process có thể cùng nghĩ mình đang giữ quyền sở hữu nếu hệ thống fencing/quorum không chính xác.

## 11. Thực hành trên cluster lab: phân bố và gián đoạn có kiểm soát

**Điều kiện:** namespace dành riêng cho lab, có quyền tạo Deployment, Service và PDB; cluster có **ít nhất ba node đủ điều kiện** nếu muốn kiểm tra anti-affinity cứng. Nếu muốn xem đa zone thật, cluster phải có node nằm trong **ít nhất hai hoặc ba zone vật lý khác nhau** với nhãn đáng tin cậy. Không gắn nhãn zone giả để coi như đã thử được khả năng chịu lỗi zone.

### Phần A — Khởi tạo Deployment và PDB

Tạo namespace riêng:

~~~bash
kubectl create namespace ha-lab
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname
~~~

Lưu manifest dưới tên **ha-web.yml** trên máy thực hành:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ha-web
  namespace: ha-lab
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: ha-web
  template:
    metadata:
      labels:
        app: ha-web
    spec:
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: ha-web
              topologyKey: kubernetes.io/hostname
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: ha-web
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: "50m"
              memory: "64Mi"
            limits:
              memory: "256Mi"
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: ha-web
  namespace: ha-lab
spec:
  selector:
    app: ha-web
  ports:
    - port: 80
      targetPort: 80
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: ha-web
  namespace: ha-lab
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: ha-web
~~~

**Mục đích thiết kế lab:**

- Anti-affinity cứng đảm bảo không đặt hai Pod **ha-web** lên cùng hostname/node trong điều kiện scheduler thông thường.
- Topology spread dạng **ScheduleAnyway** ưu tiên phân tán theo zone nhưng không làm Pod Pending chỉ vì chưa cân bằng zone.
- **maxSurge: 1** có thể khiến rollout bản mới kẹt khi chỉ có đúng ba node và anti-affinity cứng. Đây là cơ hội học về mâu thuẫn giữa khả năng rollout và ràng buộc node.
- **PDB minAvailable: 2** bảo vệ các eviction tự nguyện qua API phù hợp; PDB không bảo vệ thao tác delete Pod trực tiếp.
- Image **nginx:stable-alpine** dành cho lab; production cần pin version/digest đã kiểm thử. Cluster cần pull được image; nếu bị chặn, thay bằng image nội bộ tương đương.

Áp dụng và quan sát:

~~~bash
kubectl apply -f ha-web.yml
kubectl -n ha-lab rollout status deployment/ha-web
kubectl -n ha-lab get pods -o wide --show-labels
kubectl -n ha-lab get deployment,svc,pdb
kubectl get nodes -L topology.kubernetes.io/zone
~~~

Nếu ba Pod không Ready hoặc Pending, đọc events và kiểm tra xem cluster thực sự có ít nhất ba node phù hợp. Không nới constraint trước khi ghi được nguyên nhân.

### Phần B — Xác minh phân bố và khả dụng

Lập bảng **Pod → node → zone** từ hai lệnh get. Cần trả lời:

1. Ba Pod có nằm trên ba node khác nhau không?
2. Nếu có ba zone, Pod có phân bố một Pod/zone không? Nếu không, zone label/capacity và ưu tiên mềm giải thích thế nào?
3. Nếu mất một Pod, hai Pod còn lại có đủ năng lực phục vụ lượng request dự kiến không? Đừng dựa vào mỗi trạng thái Ready.
4. PDB hiển thị **disruptionsAllowed** bao nhiêu khi tất cả Pod đều khỏe?

Để mô phỏng **Pod crash** trong namespace lab, có thể xóa **một Pod được Deployment quản lý**:

~~~bash
kubectl -n ha-lab get pods -l app=ha-web
kubectl -n ha-lab delete pod HA_WEB_POD_NAME
kubectl -n ha-lab get pods -o wide -w
~~~

Thay **HA_WEB_POD_NAME** bằng tên một Pod thật. Chỉ thực hiện trong **ha-lab** do bạn quản lý. Đây là **xóa Pod trực tiếp**, không phải mô phỏng đầy đủ lỗi node/zone và **không bị PDB ngăn theo cùng cách Eviction API**. Kỳ vọng ReplicaSet tạo lại Pod trên một node hợp lệ; việc replica mới có Ready ngay hay không phụ thuộc capacity, image, probes và anti-affinity.

### Phần C — Kiểm tra tình huống scale-up vượt capacity

Chỉ trong cluster lab, thử tăng lên **4 replica** nếu có đúng ba node phù hợp:

~~~bash
kubectl -n ha-lab scale deployment/ha-web --replicas=4
kubectl -n ha-lab get pods -o wide
kubectl -n ha-lab get events --sort-by=.lastTimestamp
~~~

**Kỳ vọng khi chỉ có ba node eligible:** Pod thứ tư có thể Pending vì anti-affinity cứng; đây là hành vi bảo vệ ràng buộc node, không nhất thiết là lỗi scheduler. Nếu có node thứ tư phù hợp hoặc autoscaler tạo node mới, Pod có thể được đặt bình thường.

Khôi phục số replica mong muốn:

~~~bash
kubectl -n ha-lab scale deployment/ha-web --replicas=3
kubectl -n ha-lab rollout status deployment/ha-web
kubectl -n ha-lab get pods -o wide
~~~

**Không dùng kubectl drain hoặc cordon node đang phục vụ các workload khác** chỉ để làm lab. Muốn diễn tập mất node/zone thật, dùng cluster staging chuyên dụng, phương án hoàn nguyên rõ ràng và phối hợp với đội hạ tầng. Việc tăng/sửa số replica trong lab không chứng minh cluster đã chịu được mất zone.

### Phần D — Báo cáo kết quả

| Phép thử | Bằng chứng cần nộp | Kết luận được phép rút ra |
| --- | --- | --- |
| Ba replica Ready | Deployment, Pod status | Controller duy trì số Pod; chưa chứng minh chịu được mất zone |
| Pod → node → zone | Pod placement và node labels | Mức phân tán theo failure domain |
| PDB minAvailable=2 | PDB status và disruptionsAllowed | Ngân sách eviction tự nguyện tại thời điểm quan sát |
| Xóa một Pod lab | Pod cũ kết thúc, Pod mới tạo và Ready | Khả năng reconciliation, không tương đương mất node |
| Tăng lên bốn replica | Pod placement hoặc FailedScheduling | Ảnh hưởng của anti-affinity và capacity |
| Khôi phục ba replica | Deployment Ready, không còn Pod Pending ngoài dự kiến | Trở về trạng thái mong muốn |

Dọn dẹp **chỉ khi namespace ha-lab được tạo riêng cho bài thực hành và không có tài nguyên khác cần giữ**:

~~~bash
kubectl delete namespace ha-lab
~~~

## 12. Case study: rollout thành công nhưng mất zone vẫn gián đoạn

Một nhóm triển khai **checkout-api** có **6 replica**, HPA tối đa 12, chia đều mỗi zone 2 Pod. Đội vận hành coi đây là cấu hình chịu lỗi zone. Sau sự cố zone B, người dùng bắt đầu thấy HTTP 503 và p99 tăng mạnh trong vài phút.

**Quan sát:**

- Deployment còn 4 Pod Ready ở zone A/C, nhưng đây chỉ đủ xử lý khoảng 2/3 tải cao điểm.
- Ingress tiếp tục chuyển lưu lượng tới các endpoint khỏe sau khoảng trễ cập nhật; một số request trong giai đoạn chuyển tiếp bị timeout.
- HPA yêu cầu thêm Pod, nhưng node ở A/C gần hết **allocatable CPU**; Pod mới Pending.
- Node autoscaler cần thêm thời gian bổ sung node, và Pod mới phải pull image, khởi động, warm-up.
- Database replica đọc đang đặt ở zone B, làm tăng độ trễ dependency cho các Pod còn lại.

**Cách phân tích và cải tiến:**

1. Đọc SLI của checkout và timeline để tính tác động thực, không chỉ thời gian Pod NotReady.
2. Tính lại capacity theo mô hình **N−1 zone**: 6 Pod tổng không đủ nếu tải đỉnh cần 6 Pod sau mất zone.
3. Tăng dự phòng **sẵn sàng phục vụ** hoặc giảm nhu cầu xử lý mỗi request, đồng thời xác nhận giới hạn node/IP/quota ở A/C.
4. Kiểm tra topology spread, readiness, thời gian endpoint failover và hành vi retry của client.
5. Thiết kế lại HA cho database, bảo đảm sau mất zone còn quorum/replica dữ liệu và đường truy cập cần thiết.
6. Diễn tập lại trong môi trường riêng với tải đại diện, đo **thời gian hồi phục** và xác nhận SLO.

Bài học: **số replica và phân bố chỉ giải quyết một phần của availability**. Mục tiêu cuối cùng là người dùng vẫn hoàn tất tác vụ ở ngưỡng chất lượng chấp nhận được khi một miền lỗi biến mất.

## 13. Sai lầm thường gặp và checklist nghiệm thu

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Tăng replicas nhưng không xem Pod nằm ở đâu | Tất cả Pod có thể cùng node hoặc zone | Kiểm tra placement thật và cấu hình topology |
| Tin rằng maxSkew luôn bảo đảm số zone tối thiểu | Scheduler có thể chỉ thấy ít eligible domains | Xác định labels, capacity, điều kiện và yêu cầu minDomains khi phù hợp |
| Dùng anti-affinity cứng theo zone cho nhiều Pod/zone | Pod Pending dù cluster còn chỗ | Dùng topology spread khi cần cân bằng số lượng |
| Bỏ qua tài nguyên của maxSurge | Rollout không tạo được Pod mới | Dự phòng capacity cho rolling update và anti-affinity |
| Xem PDB như biện pháp chống mất node đột ngột | Vẫn mất Pod khi node/zone chết | Thiết kế replica, phân tán và capacity cho involuntary disruption |
| Đặt PDB quá chặt | Drain/autoscaler bị kẹt | Tính disruptionsAllowed và khả năng tạo replacement |
| Giữ đủ Pod Ready nhưng không đủ throughput | Latency/5xx tăng khi mất zone | Load test và tính capacity N−1 dựa trên SLO |
| Chỉ dựa vào HPA sau khi zone mất | Thời gian scale-up có thể vượt RTO | Dự phòng sẵn, kiểm tra node autoscaler và warm-up |
| Giả định zone trở lại sẽ tự tái cân bằng | Pod vẫn lệch ở zone còn hoạt động | Kiểm tra placement, tái cân bằng có kế hoạch |
| Phân tán Pod nhưng DB/ingress một điểm lỗi | Dịch vụ vẫn mất khả dụng | Phân tích các phụ thuộc và failover end-to-end |
| Probe thiếu chính xác, shutdown không graceful | Request thất bại trong rollout hoặc eviction | Cấu hình probe, readiness, termination và client retry phù hợp |
| Kiểm thử bằng xóa một Pod rồi tuyên bố HA toàn zone | Không tái hiện mất node/network/zone | Diễn tập trong cluster riêng với kịch bản hạ tầng thực tế |

**Checklist trước khi đưa workload vào production:**

- **SLO và miền lỗi:** biết rõ cần chịu mất một Pod, node hay zone; có con số RTO/SLO và tải đỉnh.
- **Replica và capacity:** số Pod còn lại khi mất miền lớn nhất vẫn đủ throughput; có dự phòng để rollout, scale và warm-up.
- **Topology:** node có nhãn zone/hostname tin cậy; scheduler rải Pod theo đúng constraints; không có Pending bất ngờ.
- **Disruption control:** PDB được định nghĩa theo nhu cầu bảo trì, rollout có maxSurge/maxUnavailable hợp lý và drain đã có quy trình.
- **Traffic:** readiness, Service/EndpointSlice, ingress/gateway, graceful shutdown và retry được thử với lỗi thật.
- **Dependency:** DNS, storage, database, queue, egress và network path không phá vỡ mục tiêu chịu lỗi.
- **Observability:** dashboard hiển thị SLI, replica theo node/zone, Pending, rollout, HPA, node capacity, sự kiện và alerts có runbook.
- **Diễn tập:** có kết quả kiểm chứng khi Pod mất, rollout, node không khả dụng và kịch bản zone outage trên môi trường phù hợp.
- **Vận hành an toàn:** manifest được quản lý theo trạng thái mong muốn, thay đổi có review/rollback, và trách nhiệm từng nhóm rõ ràng.

Bố trí nhiều bản sao trong Kubernetes là **điều kiện cần để tăng khả dụng, nhưng cần kiểm chứng ở đúng miền lỗi**. Khi phối hợp phân bố node/zone, năng lực chịu tải sau mất miền, readiness, PDB, rollout và dependency HA, đội vận hành có thể giảm phạm vi gián đoạn và khôi phục workload một cách có kiểm soát.
