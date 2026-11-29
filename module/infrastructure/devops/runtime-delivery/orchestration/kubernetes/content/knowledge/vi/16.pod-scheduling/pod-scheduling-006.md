# TopologySpreadConstraints để phân tán Pod theo node hoặc vùng

Một Deployment có sáu replicas, nhưng cả sáu Pod vô tình được đặt trên cùng một worker node. Khi node đó gặp sự cố, cả sáu bản sao đều mất khả năng phục vụ. Trong tình huống khác, sáu Pod nằm trên ba node khác nhau nhưng cả ba node lại thuộc một availability zone. Khi zone gặp sự cố, dịch vụ vẫn chịu tác động gần như toàn bộ.

**TopologySpreadConstraints** giúp Kubernetes scheduler phân tán **Pod mới** theo những miền hạ tầng (*topology domains*) như node hoặc zone, thay vì chỉ quan tâm số replicas. Nó cho phép nói rõ **mức chênh số Pod mong muốn**, và lựa chọn **giữ ràng buộc cứng** hay **ưu tiên mềm** khi cluster không có đủ nơi đặt.

Bài học thuộc chương **Lập lịch Pod** trong module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Chủ đề gắn với cơ chế điều phối Pod, Deployment và Service, networking, lưu trữ, scheduling, RBAC và autoscaling theo nguyên tắc **trạng thái mong muốn** (*desired state*) và vận hành an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **topologyKey**, **topology domain**, **labelSelector**, **maxSkew** và **whenUnsatisfiable**.
- Tạo constraint trải Pod theo **kubernetes.io/hostname** và **topology.kubernetes.io/zone**.
- Phân biệt **DoNotSchedule** với **ScheduleAnyway**, và mô tả hậu quả khi cluster thiếu node hoặc zone.
- Tính độ lệch (*skew*) trong ví dụ ba zone, cả khi một zone chưa có Pod.
- Hiểu điều kiện **minDomains** và ý nghĩa của **eligible domains**.
- Hiểu **nodeAffinityPolicy**, **nodeTaintsPolicy** và **matchLabelKeys** khi cluster hỗ trợ các field này.
- Kết hợp spread theo node/zone với resource requests, node affinity, taints/tolerations, Pod anti-affinity và PVC topology.
- Dự đoán tác động với Deployment RollingUpdate, HPA, Cluster Autoscaler và mất một zone.
- Thực hành Deployment trong namespace lab, quan sát phân bố Pod theo node mà không chỉnh nhãn hoặc taint của node.
- Chẩn đoán Pod Pending và phân biệt lỗi topology spread với thiếu tài nguyên hoặc các constraint khác.

## 2. Vì sao nhiều replicas chưa đủ để bảo đảm phân bố?

**Deployment.spec.replicas: 4** có nghĩa controller mong muốn bốn Pod. Nó **không tự bảo đảm** bốn Pod nằm trên bốn node hoặc trải qua hai zone.

~~~text
Trường hợp A - không có ràng buộc phân tán:

Zone east
  Node east-1: api-1, api-2, api-3, api-4

Zone west
  Node west-1: không có API Pod

Nếu east-1 hoặc toàn zone east hỏng, tất cả replicas bị ảnh hưởng.
~~~

~~~text
Trường hợp B - đã phân tán theo các fault domains:

Zone east
  Node east-1: api-1
  Node east-2: api-2

Zone west
  Node west-1: api-3
  Node west-2: api-4

Mất một node hoặc một zone không nhất thiết làm mất mọi replicas.
~~~

**Topology spread** tác động tới quyết định *đặt Pod ở đâu*, không phải cơ chế làm dịch vụ tự có HA hoàn chỉnh. Dù Pod trải đều, một database dùng chung, cấu hình readiness không phù hợp, DNS, load balancer hoặc storage vẫn có thể trở thành điểm lỗi chung.

Các thành phần Deployment/Service/PDB/Ingress và bản thân ứng dụng phải phối hợp để xử lý thất bại theo fault domain mong muốn.

## 3. Topology domain và nhãn của node

Một **topology domain** là nhóm node mang **cùng một giá trị của node label** được chọn bằng **topologyKey**.

| topologyKey | Domain biểu thị | Tình huống dùng |
| --- | --- | --- |
| **kubernetes.io/hostname** | Một node theo hostname label | Cân bằng Pod giữa các node |
| **topology.kubernetes.io/zone** | Một availability zone | Cân bằng Pod giữa các vùng |
| **topology.kubernetes.io/region** | Một region | Khi kiến trúc đa region thực sự phù hợp |
| **infra.example.com/rack** | Một rack từ custom node label | Khi rack là failure domain cần quản lý |

Giả sử node labels:

~~~text
node-a: hostname=node-a, zone=east
node-b: hostname=node-b, zone=east
node-c: hostname=node-c, zone=west
~~~

Với **topologyKey=kubernetes.io/hostname**, có ba domain; với **topologyKey=topology.kubernetes.io/zone**, có hai domain.

~~~mermaid
flowchart TD
    C["Cluster"] --> E["Zone east"]
    C --> W["Zone west"]
    E --> A["Node a"]
    E --> B["Node b"]
    W --> D["Node c"]
    A --> P1["Pod api-1"]
    B --> P2["Pod api-2"]
    D --> P3["Pod api-3"]
~~~

Kiểm tra labels trên **cluster thật**, không suy từ tên node:

~~~bash
kubectl get nodes -L kubernetes.io/hostname,topology.kubernetes.io/zone
kubectl get nodes --show-labels
kubectl get nodes -l 'topology.kubernetes.io/zone'
~~~

Một cluster bare-metal hoặc cluster thử nghiệm có thể **không có zone labels**. Node thiếu topologyKey không thể được dùng làm một domain như thiết kế mong muốn. Node labels cũng cần **phản ánh fault domain vật lý thật**: hai rack độc lập bị gắn cùng một zone label sẽ khiến biểu đồ trải rộng không thể hiện đúng khả năng chịu lỗi.

### 3.1. Chọn node hay zone?

- Muốn giảm rủi ro mất một node: topologyKey **kubernetes.io/hostname**.
- Muốn giảm rủi ro mất một availability zone: topologyKey **topology.kubernetes.io/zone**.
- Muốn cả hai: kết hợp các constraints có đánh giá ưu tiên phù hợp.
- Muốn đúng một agent trên từng node: thường cần **DaemonSet**, không chỉ Deployment với topology spread.

Một Pod nằm trên **node-a** được tính trong hostname domain **node-a** và zone domain **east**. Cùng một Pod ảnh hưởng tới phép đếm của nhiều constraints khác nhau.

## 4. Cấu trúc topologySpreadConstraints

Một constraint trong **Pod.spec**:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app.kubernetes.io/name: checkout-api
~~~

| Field | Vai trò |
| --- | --- |
| **maxSkew** | Độ lệch số Pod tối đa theo semantics của constraint, phải là số nguyên dương |
| **topologyKey** | Khóa node label dùng để chia domain |
| **whenUnsatisfiable** | **DoNotSchedule** hoặc **ScheduleAnyway** |
| **labelSelector** | Chọn những Pod được đếm để đánh giá mức trải rộng |
| **minDomains** | Số eligible domains tối thiểu; thay cách tính global minimum khi thiếu domain |
| **nodeAffinityPolicy** | Cách xét nodeSelector/nodeAffinity trong eligible domains |
| **nodeTaintsPolicy** | Cách xét taints/tolerations trong eligible domains |
| **matchLabelKeys** | Bổ sung điều kiện chọn Pod từ giá trị label của Pod đang được schedule |

Các field nâng cao có điều kiện hỗ trợ theo phiên bản Kubernetes. Luôn xác minh với **API server/scheduler của cluster**; các ví dụ tập trung ngữ nghĩa cốt lõi.

### 4.1. labelSelector chọn Pod, topologyKey chọn Node

~~~yaml
topologyKey: topology.kubernetes.io/zone
labelSelector:
  matchLabels:
    app.kubernetes.io/name: checkout-api
~~~

- **topologyKey** xem **Node labels**, xác định những domain như east/west.
- **labelSelector** xem **Pod labels**, xác định Pod nào được đếm khi tính skew.
- Phép đếm phù hợp được xét trong **namespace của Pod đang schedule** theo quy tắc constraint.

Nếu có hai Deployment:

~~~text
checkout-api:    app=checkout,component=api
checkout-worker: app=checkout,component=worker
~~~

Một spread labelSelector chỉ chọn **app=checkout** có thể đếm cả API và worker. Khi mục tiêu là rải Pod API, dùng selector đủ cụ thể:

~~~yaml
labelSelector:
  matchLabels:
    app: checkout
    component: api
~~~

Bảo đảm Pod template mang đúng những labels được chọn. Không dùng tên Deployment, ownerReference hoặc Service selector như phép thay thế mặc định cho labelSelector của topology spread.

### 4.2. Selector không phải ràng buộc về quyền sở hữu

Pod mang nhãn **app=checkout** không nhất thiết thuộc Deployment checkout-api; nó có thể thuộc Deployment khác hoặc là Pod độc lập. Topology spread quan tâm **labels khớp selector**, không tự bó hẹp bằng ownerReferences. Một selector quá rộng hoặc quá hẹp có thể khiến scheduler phân bố Pod khác ý định.

## 5. maxSkew và phép đếm theo domain

Với **whenUnsatisfiable=DoNotSchedule**, cách hiểu đơn giản:

\[
\text{skew của vị trí thử} = \text{số Pod trong domain sau khi thêm Pod mới} - \text{global minimum}
\]

**Global minimum** thông thường là số matching Pods nhỏ nhất trong các **eligible domains**. Khi **minDomains** được cấu hình và số eligible domains thấp hơn ngưỡng, global minimum được dùng là **0**.

Đây là phép tính khái niệm cho một candidate node; scheduler còn xem các plugins/ràng buộc khác và trạng thái Pod thay đổi theo thời điểm.

### 5.1. Ba zone, maxSkew=1

| Zone | Số Pod phù hợp hiện có |
| --- | ---: |
| zone-a | 2 |
| zone-b | 1 |
| zone-c | 1 |
| **Global minimum** | **1** |

Thử thêm một Pod:

| Zone thử | Count mới | Skew so min=1 | Kết quả với DoNotSchedule |
| --- | ---: | ---: | --- |
| zone-a | 3 | 2 | Không phù hợp |
| zone-b | 2 | 1 | Có thể phù hợp |
| zone-c | 2 | 1 | Có thể phù hợp |

Nếu cả b và c có node đáp ứng requests/taints/affinity, scheduler có thể chọn một trong hai. MaxSkew không trực tiếp chỉ định tên node.

### 5.2. Một zone chưa có Pod

~~~text
zone-a: 2 Pods
zone-b: 1 Pod
zone-c: 0 Pods
global minimum: 0
maxSkew: 1
~~~

Thêm vào a tạo count=3 và skew=3; thêm vào b tạo count=2 và skew=2; thêm vào c tạo count=1 và skew=1. Theo hard spread, **zone-c là domain được phép trong ví dụ này**, giả sử đủ điều kiện khác.

Nếu zone-c chỉ có node thiếu CPU hoặc không thể mount PVC, Pod mới có thể Pending thay vì được đặt vào một trong các zone đông hơn.

### 5.3. maxSkew=1 không đồng nghĩa mỗi node tối đa một Pod

Nếu cluster chỉ có **một eligible domain** và dùng minDomains mặc định, global minimum cũng đến từ domain duy nhất. Thêm Pod vào domain đó vẫn có thể giữ skew hợp lệ.

~~~text
Cluster chỉ có node-a đủ điều kiện:
  node-a: api-1, api-2, api-3, api-4

Topology spread theo hostname, maxSkew=1 không tự cấm kết quả này.
~~~

Nếu yêu cầu **không bao giờ đặt hai matching Pods cùng node**, cần cân nhắc **required podAntiAffinity**; nếu cần một số domain tối thiểu, xem **minDomains** với ý thức rằng Pod có thể Pending khi hạ tầng thiếu node.

## 6. DoNotSchedule và ScheduleAnyway

### 6.1. DoNotSchedule: ràng buộc cứng

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: api
~~~

Scheduler loại candidate placement nếu nó làm skew vượt giới hạn. Nếu không có node nào thỏa constraint này cùng mọi hard constraint khác, Pod có thể **Pending/Unschedulable**.

Điểm mạnh: bảo vệ chính sách không tập trung quá mức ở domain vốn đã đông.

Đánh đổi: **available replicas** có thể thấp hơn desired replicas khi zone đang trống thiếu capacity, thiếu nhãn, hoặc bị ràng buộc khác loại bỏ. Đây là một quyết định availability, không chỉ là chỉnh số YAML.

### 6.2. ScheduleAnyway: ưu tiên mềm

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app: api
~~~

Scheduler ưu tiên những lựa chọn giúp cải thiện phân bố trong giai đoạn scoring nhưng **có thể đặt Pod vào nơi skew lớn hơn**. Với ScheduleAnyway, maxSkew không hoạt động như ngưỡng từ chối cứng giống DoNotSchedule.

**ScheduleAnyway không vô hiệu hóa nodeSelector, resource requests, taints, PVC topology hoặc hard affinity**. Nếu Pod Pending do những điều kiện này, đổi DoNotSchedule thành ScheduleAnyway không tự giải quyết vấn đề.

| So sánh | DoNotSchedule | ScheduleAnyway |
| --- | --- | --- |
| Phân loại | Hard constraint | Soft preference |
| Khi không giữ được skew | Có thể để Pod Pending | Có thể chấp nhận phân bố kém đều |
| Hỗ trợ khả năng chạy đủ replicas khi thiếu zone | Hạn chế hơn | Linh hoạt hơn |
| Bảo đảm mọi zone đều có Pod? | Không | Không |
| Dùng khi | Có yêu cầu chịu lỗi bắt buộc theo domain | Ưu tiên phân tán nhưng không muốn block vì skew |
| Rủi ro | Không đạt replicas | Tập trung vào ít domain hơn mong muốn |

### 6.3. Chọn theo mục tiêu dịch vụ

- API nhiều replicas có yêu cầu chịu lỗi và đủ node pools ở các zone: cân nhắc **DoNotSchedule**.
- Batch worker cần tận dụng node rảnh và xử lý backlog: cân nhắc **ScheduleAnyway**.
- Workload gắn PVC chỉ ở một zone: thiết kế storage hoặc locality trước khi yêu cầu cross-zone hard spread.
- Agent phải chạy trên từng node: thường phù hợp **DaemonSet** hơn.

Không áp dụng hard spread chỉ để làm báo cáo đẹp: phải biết rõ tổ chức có chấp nhận thiếu capacity khi zone suy giảm hay không.

## 7. minDomains: khi số vùng đủ điều kiện thấp hơn mong muốn

**minDomains** định nghĩa số **eligible domains** tối thiểu được yêu cầu trong phép tính skew. Trường này chỉ dùng với **whenUnsatisfiable: DoNotSchedule** theo ngữ nghĩa được hỗ trợ trên phiên bản Kubernetes tương ứng.

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    minDomains: 3
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: payment-api
~~~

Nếu có từ ba eligible zones trở lên, global minimum lấy số matching Pods thấp nhất trong các zone đó. Nếu chỉ còn **ít hơn ba zones đủ điều kiện**, global minimum của constraint được coi là **0**.

### 7.1. Ví dụ mất một zone

Giả sử:

~~~text
minDomains = 3
maxSkew = 1
zone-a: 1 Pod
zone-b: 1 Pod
zone-c: không có eligible node

Số eligible domains chỉ còn 2 (< 3).
Global minimum dùng cho skew = 0.
~~~

Đặt Pod tiếp theo vào a hoặc b sẽ tạo count=2, skew=2 so với minimum 0. Với **DoNotSchedule**, candidate đó không đáp ứng constraint. Pod có thể Pending dù a hoặc b còn CPU/memory.

Đây là trade-off có chủ đích: **giữ mục tiêu phân tán nghiêm ngặt** nhưng có thể **không khôi phục đủ replicas khi thiếu zone**. Một dịch vụ ưu tiên duy trì throughput có thể cần chính sách linh hoạt hơn.

### 7.2. minDomains không sinh ra hạ tầng

**minDomains: 3** không tự:

- Tạo một availability zone mới trong cloud.
- Tạo node pool ở zone chưa có.
- Di chuyển Pod đang Running sang zone khác.
- Đảm bảo Cluster Autoscaler có thể thêm node ở đúng zone.
- Khắc phục một PV chỉ khả dụng trong một zone.

Trước khi đặt minDomains, đội vận hành phải biết node pools, quota, capacity và các storage classes thực sự bao phủ những vùng nào.

### 7.3. Mặc định minDomains

Khi không khai báo **minDomains**, cách tính tương đương ngưỡng domain tối thiểu mặc định **1** trong những phiên bản hỗ trợ. Vì vậy một domain duy nhất không tự khiến mọi Pod thêm bị cấm. Nếu bài toán yêu cầu tối thiểu hai node/zone trước khi tăng số replicas, cần mô hình ràng buộc phù hợp và kiểm thử sự cố domain biến mất.

## 8. Eligible domains và nodeAffinityPolicy/nodeTaintsPolicy

Không phải tất cả node có nhãn zone đều là lựa chọn hợp lệ cho một Pod. Node có thể khác OS/architecture, không có CPU/memory, bị taint hoặc không hỗ trợ PVC.

### 8.1. nodeAffinityPolicy

**nodeAffinityPolicy** ảnh hưởng cách scheduler tính eligible domains theo **nodeSelector** và **nodeAffinity** của Pod:

- **Honor:** tính đến những ràng buộc này khi xác định eligible nodes/domains.
- **Ignore:** bỏ qua chúng **trong phép tính spread**, không phải trong placement cuối cùng.

Trên các phiên bản hỗ trợ, mặc định khi không khai báo thường tương đương **Honor**.

Ví dụ Pod chỉ chạy Linux:

~~~yaml
nodeSelector:
  kubernetes.io/os: linux
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    nodeAffinityPolicy: Honor
    labelSelector:
      matchLabels:
        app: api
~~~

Nếu zone-west chỉ có Windows nodes, zone-west không được tính là một eligible zone Linux theo chính sách Honor. **Ignore không cho phép Pod Linux chạy trên Windows node** khi hard nodeSelector vẫn tồn tại; nó chỉ thay cách tính skew.

### 8.2. nodeTaintsPolicy

**nodeTaintsPolicy** có ý nghĩa tương tự nhưng cho **node taints**:

- **Honor:** xét taints và tolerations khi xác định các eligible nodes cho spread.
- **Ignore:** bỏ qua taints trong phép tính domain/skew.

Mặc định không khai báo thường tương đương **Ignore** trên các phiên bản hỗ trợ.

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    nodeAffinityPolicy: Honor
    nodeTaintsPolicy: Honor
    labelSelector:
      matchLabels:
        app: api
~~~

Giả sử zone-west chỉ có nodes mang **dedicated=database:NoSchedule** mà API Pod không tolerates:

- Nếu dùng **Honor**, những nodes không thể nhận Pod vì taints sẽ không được dùng làm eligible nodes của constraint theo quy tắc tương ứng.
- Nếu dùng **Ignore**, chúng có thể ảnh hưởng việc tính domain dù Pod không thực sự schedule được lên chúng.
- Ở cả hai trường hợp, scheduler vẫn xét **NoSchedule taint** trong placement cuối.

**Không thêm toleration cho mọi taint chỉ để làm số domain tăng**. Điều này có thể cho phép app chạy trên node control-plane, database hoặc node chuyên dụng trái với chính sách vận hành.

### 8.3. Tập domains không đồng nghĩa tập nodes còn capacity

Ngay cả khi node được tính vào domain của spread, một Pod mới vẫn cần đủ resource requests, phù hợp volume topology, port/device và các constraints khác. Eligible domain theo spread là một phần của bài toán scheduling, **không phải cam kết một node trong domain chắc chắn đủ tài nguyên tại thời điểm bind**.

| Thành phần | Thay đổi điều gì? | Không làm điều gì? |
| --- | --- | --- |
| nodeAffinityPolicy | Cách xét affinity/selector khi tính eligible domains | Không vượt qua hard nodeSelector khi đặt Pod |
| nodeTaintsPolicy | Cách xét taints/tolerations trong phép tính | Không cấp toleration thật |
| topologyKey | Cách nhóm node theo nhãn | Không thêm nhãn hoặc node |
| labelSelector | Pod nào được đếm | Không thay Deployment ownership |
| minDomains | Global minimum khi thiếu domains | Không mở rộng cloud zone |
| resource requests | Node nào đủ ngân sách requests | Không bảo đảm runtime usage luôn nhỏ |

## 9. Phối hợp spread theo zone và hostname

Có thể khai báo nhiều constraints, ví dụ **hard spread theo zone** và **soft spread theo hostname**:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app.kubernetes.io/name: checkout-api
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app.kubernetes.io/name: checkout-api
~~~

Cấu hình này đặt:

- **Zone:** không vượt ngưỡng chênh hard giữa các zone đủ điều kiện.
- **Hostname:** trong các node đã qua hard filters, ưu tiên node giúp phân bố theo hostname tốt hơn.

Nếu có nhiều **DoNotSchedule constraints**, một node phải thỏa tất cả hard constraints liên quan. Các **ScheduleAnyway** constraints tham gia scoring, không trở thành điều kiện chặn cứng.

### 9.1. Ví dụ hai zone, mỗi zone hai node

~~~text
Zone east                 Zone west
  node-e1                  node-w1
  node-e2                  node-w2
~~~

Với bốn replicas, phân bố mong muốn có thể là:

~~~text
Zone east: 2 Pods         Zone west: 2 Pods
  node-e1: 1                node-w1: 1
  node-e2: 1                node-w2: 1
~~~

**Kết quả này không được bảo đảm tuyệt đối** nếu hostname chỉ là soft preference. Ví dụ node-e2 thiếu memory, hai Pod zone east có thể cùng ở node-e1 mà vẫn thỏa hard zone constraint.

### 9.2. Khi nào không nên hard cả zone và hostname?

Nếu cluster ít node, có một số nodes nhiều CPU nhưng các nodes khác đã đầy, hard đồng thời zone và hostname có thể gây Pending khi một trong các miền không còn lựa chọn hợp lệ.

Cần thống nhất mục tiêu:

- **Phân bố nghiêm ngặt:** chấp nhận chưa đạt replicas nếu không đủ fault domains.
- **Ưu tiên phục vụ:** chấp nhận Pod tập trung tạm thời để duy trì throughput.

Không có cấu hình duy nhất tối ưu cho tất cả loại workload.

## 10. So sánh topology spread với Pod anti-affinity

**Required podAntiAffinity** cho các Pod cùng nhãn:

~~~yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app.kubernetes.io/name: checkout-api
        topologyKey: kubernetes.io/hostname
~~~

Ràng buộc này ngăn Pod checkout-api mới đặt vào hostname domain đã có matching Pod. Nếu chỉ có hai nodes phù hợp mà muốn chạy ba replicas, Pod thứ ba có thể Pending.

| Cơ chế | Ngữ nghĩa cốt lõi | Trường hợp sử dụng |
| --- | --- | --- |
| Topology spread **DoNotSchedule**, maxSkew=1 | Giữ chênh số matching Pods trong ngưỡng | Cân bằng theo node/zone |
| Topology spread **ScheduleAnyway** | Ưu tiên cân bằng khi scoring | Ưu tiên spread nhưng không chặn vì skew |
| **Required podAntiAffinity** | Không cho Pod mới cùng domain với Pod khớp | Tối đa một Pod khớp/domain |
| **Preferred podAntiAffinity** | Ưu tiên tránh cùng domain | Phân tán linh hoạt |
| **nodeAffinity/nodeSelector** | Chọn những node được phép chạy | Ràng buộc OS, zone/pool, hardware |
| **Taints/tolerations** | Quyền được xếp lịch vào node có taint | Tách dedicated pools |

**Topology spread maxSkew=1 không phải từ đồng nghĩa với required anti-affinity.** Khi chỉ một eligible domain, spread có thể vẫn cho nhiều Pod nằm chung, còn required anti-affinity tiếp tục cấm đồng vị theo selector.

Ngược lại, required anti-affinity hạn chế số replicas tối đa theo số domains; topology spread cho phép mức 2/2/1 trên ba nodes nếu đáp ứng skew.

### 10.1. Anti-affinity không phải phương án thay thế capacity planning

Nếu HPA muốn mở rộng từ ba lên mười Pod nhưng chỉ có năm nodes đủ điều kiện và hard anti-affinity, năm Pod còn lại có thể Pending. Cluster Autoscaler phải có khả năng bổ sung nodes đúng điều kiện, hoặc chính sách ứng dụng phải được điều chỉnh có chủ đích.

## 11. Spread không tự cân lại những Pod đang Running

Giả sử ban đầu có hai nodes, bốn Pod được đặt:

~~~text
node-a: 2 Pods
node-b: 2 Pods
~~~

Sau đó node-c tham gia cluster:

~~~text
node-a: 2 Pods
node-b: 2 Pods
node-c: 0 Pods
~~~

Scheduler **không tự di chuyển Pod Running** chỉ vì topology đã thay đổi. Chỉ khi Pod mới được tạo (scale-up, rolling update, Pod replacement...) thì scheduler mới xét phân bố tại thời điểm đó.

Có thể có **descheduler** được triển khai riêng để đề xuất eviction/rebalance theo policy, nhưng đó không phải tính năng tự động của topologySpreadConstraints. Việc eviction cần tôn trọng availability, PDB và startup time; không nên xóa Pod production hàng loạt để ép cân bằng lại.

### 11.1. Node label đổi sau khi Pod đã Running

Một Pod đã chạy không tự bị reschedule chỉ vì Node thay đổi zone label hoặc rời một nhóm nodeAffinity theo cách IgnoredDuringExecution. Những lần scheduling tiếp theo có thể nhìn topology mới. Hãy quản trị labels chuẩn xác và ổn định; không dùng đổi nhãn liên tục như một bộ điều khiển di chuyển Pod.

## 12. RollingUpdate, ReplicaSet và matchLabelKeys

Khi Deployment RollingUpdate, Pod thuộc ReplicaSet cũ và mới có thể tồn tại đồng thời. Nếu spread labelSelector chọn **app=checkout-api** chung, cả hai revision có thể được đếm trong skew.

~~~text
Deployment checkout-api:
  Revision cũ: 3 Pods
  Revision mới: 2 Pods đang rollout

Spread selector: app=checkout-api
Cả 5 Pods có thể được tính nếu cùng khớp nhãn này.
~~~

Điều này có thể phù hợp nếu mục tiêu là giữ phân bố tốt cho **toàn dịch vụ**. Nếu canary muốn rải riêng mỗi revision, cần xử lý selector chính xác hơn.

### 12.1. matchLabelKeys và pod-template-hash

Trong những phiên bản Kubernetes hỗ trợ, **matchLabelKeys** cho phép bổ sung điều kiện chọn Pod từ giá trị một số nhãn của Pod đang được schedule.

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app.kubernetes.io/name: checkout-api
    matchLabelKeys:
      - pod-template-hash
~~~

**pod-template-hash** thường do Deployment controller thêm để phân biệt các revision của ReplicaSet. Khi cluster hỗ trợ semantics đó, constraint có thể đếm các Pod của cùng revision thay vì đếm mọi revision chung.

Cần lưu ý:

- Phiên bản, feature gate và semantics merge của matchLabelKeys có thể khác nhau; luôn kiểm tra cluster.
- Không tự sửa **pod-template-hash** của Pod.
- Không giả định chia phép đếm theo revision luôn tốt hơn tính tổng; đôi khi rollout cần phân tán tổng Pod để duy trì availability.
- Pod phải có nhãn tương ứng, và selector cuối cùng phải được hiểu theo behavior của API/scheduler hiện hành.

### 12.2. Ảnh hưởng của maxSurge/maxUnavailable

Deployment RollingUpdate có thể tạo **maxSurge** Pod bổ sung trước khi xóa Pod cũ. Nếu Pod cũ vẫn được tính trong skew, việc tạo Pod mới có thể tạm thời khó đáp ứng hard spread, đặc biệt khi zone mong muốn không đủ CPU/memory.

Khi rollout treo:

~~~bash
kubectl -n production rollout status deployment/checkout-api --timeout=180s
kubectl -n production describe deployment checkout-api
kubectl -n production get replicasets,pods -l 'app.kubernetes.io/name=checkout-api' -o wide
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Đọc cả Pod Events và số Pod theo zone. Không chỉ lặp lại rollout restart để chữa một ràng buộc placement thiếu capacity.

## 13. HPA, Cluster Autoscaler và sự cố zone

### 13.1. HPA tăng replicas nhưng không tạo zone

**Horizontal Pod Autoscaler** thay số replicas mong muốn của Deployment theo metrics. Nếu topology spread hard chỉ cho phép placement ở zone hiện không còn capacity, HPA vẫn có thể làm desired replicas tăng trong khi Pod mới Pending.

Đừng đồng nhất **desiredReplicas** với **availableReplicas**. Theo dõi cả HPA status, Deployment conditions, Pod Pending và error rate nghiệp vụ.

### 13.2. Cluster Autoscaler có thể giúp khi node group hỗ trợ

Cluster Autoscaler có thể thêm nodes vào những node groups phù hợp khi Pod Unschedulable và việc thêm node thực sự giúp scheduling. Nhưng nó không tự:

- Tạo một availability zone không có node group được quản lý.
- Vượt resource quotas, node group max size hoặc cloud limits.
- Bỏ qua hard nodeAffinity/taints, volume topology hoặc architecture requirements.
- Chuyển một PVC local sang zone khác.
- Sửa Pod selector hoặc topologyKey sai.

Cần xác minh node pools có mặt tại **đúng zones và OS/architecture** mong muốn, không chỉ bật tính năng autoscaling chung.

### 13.3. Mất một zone

Khi zone-west mất kết nối:

- Các Pod ở đó có thể NotReady/Unknown hoặc bị xử lý sau khoảng thời gian theo chính sách.
- Deployment cố phục hồi desired replicas.
- DoNotSchedule cùng minDomains nghiêm ngặt có thể ngăn bổ sung Pod vào zone còn lại.
- ScheduleAnyway có thể cho phép dồn tạm vào zone khỏe nếu những hard constraints khác thỏa.

Đây là đánh đổi giữa **duy trì khả năng phục vụ khi giảm fault domains** và **giữ ràng buộc phân bố chống tập trung**.

### 13.4. PodDisruptionBudget không thay thế topology spread

**PodDisruptionBudget (PDB)** giúp kiểm soát một số **voluntary disruptions**, như eviction có kiểm soát. PDB không quyết định Pod được đặt ở node hoặc zone nào. Topology spread không thay PDB; cả hai cần kết hợp với readiness, rollout strategy và graceful shutdown.

## 14. Ràng buộc tài nguyên, network và storage

### 14.1. CPU/memory requests

Scheduler dùng effective Pod requests cùng Node Allocatable, không đơn thuần lấy CPU/memory usage từ **kubectl top**. Một zone có ít Pod nhưng hết requested headroom vẫn không thể nhận thêm Pod đáp ứng requirements.

### 14.2. Platform labels

~~~yaml
nodeSelector:
  kubernetes.io/os: linux
  kubernetes.io/arch: amd64
~~~

Một zone chỉ có Windows hoặc arm64 nodes không thể nhận Pod Linux/amd64. Đừng tính đó là eligible zone không điều kiện chỉ vì có topology label.

### 14.3. Taints và node pools

Nếu node bị taint **dedicated=gpu:NoSchedule** và Pod không tolerates, Pod không thể được đặt lên nó. NodeTaintsPolicy có thể thay cách spread tính domain nhưng **không sửa khả năng placement cuối cùng**.

### 14.4. PV/PVC và CSI topology

Local PV hoặc volume của storage class chỉ attach được tại zone-a có thể xung đột với yêu cầu hard spread sang zone-b. Đọc PersistentVolume node affinity, storage class, volume binding Events và kiểu workload stateful trước khi hạ hoặc bỏ spread.

### 14.5. HostPort, Pod count và extended resources

Một node còn CPU nhưng đã hết Pod count, hostPort bị chiếm hoặc thiếu GPU cũng có thể không nhận được Pod. Topology spread là **một phần của tập hard filters/scoring**, không phải điều kiện duy nhất.

### 14.6. Service không tự thay đổi routing do spread

Service chọn endpoints theo nhãn Pod và readiness, không tự bảo đảm routing đều theo zone chỉ vì Pod được spread. Traffic locality, EndpointSlice, ingress và service mesh có cơ chế riêng. Khi một zone lỗi, phải kiểm tra backend còn Ready và dependency/networking có cho traffic failover đúng không.

## 15. Lab thực hành: phân tán Pod theo hostname

Lab tạo một **Deployment 4 replicas** với **DoNotSchedule, maxSkew=1** và **topologyKey=kubernetes.io/hostname**. Container BusyBox in tên Pod và node bằng Downward API để quan sát phân bố. Không cần hostPath, privileged, sửa node labels hoặc tạo traffic thật.

**Điều kiện:** cluster thử nghiệm/namespace lab được cấp, kubectl, quyền tạo namespace/Deployment, image **busybox:1.36** pull được. Để thấy sự phân tán rõ ràng, nên có ít nhất **hai Linux nodes Ready, schedulable** và mang hostname label. Với một node, nhiều Pod vẫn có thể nằm chung theo semantics mặc định đã giải thích.

### Bước 1 — Kiểm tra cluster và quyền

~~~bash
kubectl config current-context
kubectl get nodes -L kubernetes.io/hostname,topology.kubernetes.io/zone,kubernetes.io/os
kubectl get nodes -l 'kubernetes.io/os=linux' -o wide
kubectl auth can-i create namespaces
~~~

Cần xác minh:

- Node thật có **kubernetes.io/hostname** chưa?
- Có bao nhiêu Linux nodes **Ready** và có thể schedule?
- Có taint **NoSchedule** hoặc node cordon làm giảm tập node cho lab không?
- Mỗi node có đủ requests nhỏ của container lab không?
- Nếu cluster hỗn hợp Windows/Linux, **nodeSelector Linux** sẽ giới hạn eligible domains tương ứng.

Nếu không có quyền xem Node (cluster-scoped), dùng thông tin topology do người vận hành cung cấp rồi quan sát Pod trong namespace lab. **Không sửa labels/taints của node sản xuất chỉ để ép kết quả**.

### Bước 2 — Tạo namespace riêng

~~~bash
kubectl create namespace topology-lab
kubectl auth can-i create deployments -n topology-lab
kubectl auth can-i list pods -n topology-lab
~~~

Nếu namespace đã tồn tại, xác nhận được phân bổ riêng và không có workload cùng tên của người khác. Nếu không thể tạo namespace, dùng namespace lab được cấp và thay đồng bộ **metadata.namespace** cùng các lệnh **-n**.

### Bước 3 — Lưu spread-demo.yaml

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: spread-demo
  namespace: topology-lab
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app.kubernetes.io/name: spread-demo
  template:
    metadata:
      labels:
        app.kubernetes.io/name: spread-demo
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app.kubernetes.io/name: spread-demo
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: demo
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "pod=$POD_NAME node=$NODE_NAME"
                sleep 60
              done
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: NODE_NAME
              valueFrom:
                fieldRef:
                  fieldPath: spec.nodeName
          resources:
            requests:
              cpu: 25m
              memory: 24Mi
            limits:
              cpu: 100m
              memory: 96Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
~~~

Tại sao đây là lab tương đối an toàn:

- **nodeSelector: kubernetes.io/os=linux** ngăn đặt image Linux lên Windows nodes.
- Không dùng quyền root, **privileged**, hostNetwork, hostPID hoặc hostPath.
- Container chỉ echo rồi sleep; không stress CPU/memory hoặc sửa hệ thống.
- **automountServiceAccountToken: false** vì không cần gọi Kubernetes API.
- Downward API cung cấp tên Pod/node mà không cần quyền **get nodes** từ trong container.
- **labelSelector** của spread khớp Pod template để phép đếm có ý nghĩa.
- Cấu hình **replicas** và **maxSkew** rõ ràng, dễ thử bằng lệnh quan sát.

Trong môi trường có Pod Security Admission hoặc runtime policy riêng, manifest có thể cần điều chỉnh nhỏ sau validation. Không vượt policy của tổ chức chỉ để chạy lab.

### Bước 4 — Kiểm tra API và áp dụng

~~~bash
kubectl apply --dry-run=server -f spread-demo.yaml
kubectl apply -f spread-demo.yaml
kubectl -n topology-lab rollout status deployment/spread-demo --timeout=180s
kubectl -n topology-lab get deployments,replicasets,pods -o wide
~~~

**--dry-run=server** kiểm tra validation và admission mà **không chạy scheduler hoặc container**. Nó không chứng minh đủ CPU/zone hay Pod sẽ được đặt vào node nào.

Nếu rollout timeout, giữ nguyên hiện trạng để đọc Events, không lặp lại rollout restart hoặc sửa node taints thiếu kiểm soát.

### Bước 5 — Đếm Pod theo Node

~~~bash
kubectl -n topology-lab get pods \
  -l 'app.kubernetes.io/name=spread-demo' \
  -o custom-columns=NAME:.metadata.name,NODE:.spec.nodeName,PHASE:.status.phase

kubectl -n topology-lab get pods \
  -l 'app.kubernetes.io/name=spread-demo' -o wide
~~~

Ghi lại số Pod ở mỗi **NODE**:

| Số nodes đủ điều kiện | Phân bố có thể thấy với 4 Pod |
| --- | --- |
| 1 | 4 trên một node vẫn có thể hợp lệ |
| 2 | Ví dụ 2/2 |
| 3 | Ví dụ 2/1/1 |
| 4 | Ví dụ 1/1/1/1 |

Đây là kết quả minh họa **khi node đáp ứng tất cả điều kiện khác**. Nếu có taints, thiếu capacity hoặc các bộ lọc của scheduler, số eligible nodes có thể ít hơn tổng node hiển thị.

Khi có hai nodes mà cuối cùng là 2/2, phép đếm chênh bằng 0. Nếu có ba nodes với 2/1/1, độ chênh giữa nhiều nhất và ít nhất là 1, đúng ý nghĩa maxSkew=1.

### Bước 6 — Đọc logs và nhãn của Pod

~~~bash
kubectl -n topology-lab logs \
  -l 'app.kubernetes.io/name=spread-demo' \
  --prefix=true --tail=4

kubectl -n topology-lab get pods \
  -l 'app.kubernetes.io/name=spread-demo' --show-labels

kubectl -n topology-lab get deployment spread-demo -o yaml
~~~

Dùng logs để kiểm tra **NODE_NAME** từ Downward API; không cần gán nhãn gì vào Node. Kiểm tra Pod labels khớp **topologySpreadConstraints.labelSelector**.

Nếu nhiều namespace cùng dùng nhãn này, spread chỉ đếm phạm vi namespace liên quan của Pod theo semantics, không gộp mọi Pod toàn cluster.

### Bước 7 — Khi Pod Pending

~~~bash
kubectl -n topology-lab get pods -o wide
kubectl -n topology-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n topology-lab describe deployment spread-demo
kubectl -n topology-lab describe pod <pod-name>
~~~

Một số kết quả có thể xảy ra:

- Event liên quan **topology spread constraint**: tính lại maxSkew, eligible domains, Node labels.
- **Insufficient cpu/memory**: yêu cầu resources vượt requested headroom trên node phù hợp.
- **Untolerated taint**: Pod không được phép chạy vào một số nodes.
- **Node affinity/selector mismatch**: node không mang Linux label hoặc hard affinity không khớp.
- **ImagePullBackOff** sau khi bind: đây là lỗi image/runtime, không phải skew filter.

Không xóa taints control-plane, không thay zone labels giả hoặc tăng quyền Pod để “đạt đúng số trên bài giảng”.

### Bước 8 — Dọn lab ban đầu

~~~bash
kubectl -n topology-lab delete deployment spread-demo --ignore-not-found
~~~

Chỉ xóa namespace topology-lab nếu do bạn tạo riêng và đã xác nhận không có tài nguyên người khác. Không dùng lệnh xóa namespace chung hoặc delete pods -A.

## 16. Thử nghiệm tùy chọn: mềm hóa spread và trải theo zone

Sau lab cơ bản, có thể tạo lại Deployment từ file đã lưu rồi thử từng thay đổi **trong namespace topology-lab**.

### 16.1. Đổi DoNotSchedule sang ScheduleAnyway

Trong file **spread-demo.yaml**, sửa:

~~~yaml
whenUnsatisfiable: ScheduleAnyway
~~~

Áp dụng:

~~~bash
kubectl diff -f spread-demo.yaml
kubectl apply --dry-run=server -f spread-demo.yaml
kubectl apply -f spread-demo.yaml
kubectl -n topology-lab rollout status deployment/spread-demo --timeout=180s
kubectl -n topology-lab get pods -l 'app.kubernetes.io/name=spread-demo' -o wide
~~~

Sửa Pod template có thể kích hoạt rollout tạo Pod mới. **kubectl diff** có thể trả exit code 1 khi thấy khác biệt; không đồng nghĩa thao tác apply lỗi.

Nếu cluster có đủ capacity và nodes, kết quả hard và soft **có thể giống nhau**. Thí nghiệm không thể chứng minh khác biệt chỉ bằng việc thấy cùng phân bố 2/2; khác biệt rõ khi hard không thể giữ skew còn soft vẫn có node thỏa các hard constraints khác.

### 16.2. Trải theo zone và hostname

Chỉ thử nếu cluster **thật sự có nhiều zone labels** và đủ nodes phù hợp. Thay đoạn **topologySpreadConstraints** của Pod template thành:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app.kubernetes.io/name: spread-demo
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app.kubernetes.io/name: spread-demo
~~~

Đây **chỉ là đoạn YAML** thuộc **spec.template.spec**, không phải manifest hoàn chỉnh để apply trực tiếp. Hãy sửa Deployment file, dùng server dry-run và theo dõi rollout; sau đó lấy Node labels để lập bảng Pod count theo zone.

Nếu cluster chỉ có một zone, không sửa nhãn node để giả lập multi-zone. Bài tập lúc đó chỉ có thể minh họa theo hostname và dùng các bảng tính lý thuyết cho zone.

### 16.3. Thử minDomains bằng suy luận, tránh gây Pod Pending không cần thiết

Nếu môi trường có hai zone nhưng bạn thử **minDomains: 3, maxSkew: 1**, hãy tính trước khả năng Pod mới Pending sau khi mỗi zone đã có một Pod. Không cần áp dụng một hard constraint cố tình khiến hệ thống đang dùng chung thiếu replicas. Với production, mọi thay đổi loại này cần có kế hoạch availability, rollback và capacity rõ ràng.

## 17. Checklist chẩn đoán Pod không được đặt như mong muốn

### 17.1. Đọc sự kiện FailedScheduling trước

~~~bash
kubectl -n production get pods -o wide
kubectl -n production describe pod <pod-name>
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Pod Pending có nhiều nguyên nhân, trong đó topology spread chỉ là một. Events là điểm bắt đầu để phân biệt thiếu tài nguyên, taints, PVC, affinity, Pod count và các constraint spread.

### 17.2. Đọc Pod spec thực tế sau admission

~~~bash
kubectl -n production get pod <pod-name> -o yaml
kubectl -n production get deployment <deployment-name> -o yaml
~~~

Đối chiếu:

- **topologySpreadConstraints** của Pod so với template của Deployment.
- **maxSkew**, topologyKey, whenUnsatisfiable và minDomains.
- **labelSelector** và matchLabelKeys; Pod có mang đúng labels được chọn không?
- **nodeSelector/required nodeAffinity**, tolerations và tài nguyên requests.
- Có RuntimeClass/Pod overhead, PV/PVC topology, HostPort hoặc device limits không?
- Pod thuộc ReplicaSet nào? Có đồng thời old/new Pods trong rollout không?

Scheduler profile hoặc admission policy ở một số cluster có thể thiết lập default topology spreading cho những Pod không khai báo. Nếu thấy hành vi ngoài mong đợi, kiểm tra chính sách cluster thay vì chỉ nhìn một manifest.

### 17.3. Kiểm tra Node labels và tập eligible domains

~~~bash
kubectl get nodes \
  -L topology.kubernetes.io/zone,kubernetes.io/hostname,kubernetes.io/os
kubectl describe node <node-name>
~~~

Với mỗi zone hoặc node:

1. Có nhãn topologyKey không?
2. Có đáp ứng OS/architecture và required nodeAffinity không?
3. Taints có làm Pod không được phép chạy ở node đó không?
4. Node Allocatable và allocated requests còn budget không?
5. Có volume/port/extended resource constraint nào loại node không?

**Tổng zone có trong cloud không đồng nghĩa tổng eligible domains của Pod.** Phải tính theo template, node policies và tình trạng cluster thực.

### 17.4. Đếm Pods theo selector và topology

~~~bash
kubectl -n production get pods \
  -l 'app.kubernetes.io/name=checkout-api' --show-labels -o wide
~~~

Từ cột NODE, tra label zone của từng node rồi tính số matching Pods ở mỗi zone. Không đếm những Pod khác namespace hoặc không khớp selector chỉ vì cùng tên ứng dụng.

Khi Deployment đang rollout, Pod counts có thể đổi theo thời điểm. Đọc các Events và status gần cùng timestamp; không coi bảng snapshot sau đó là bằng chứng chắc chắn cho quyết định scheduler đã xảy ra vài phút trước.

### 17.5. Phân biệt soft và hard

- **DoNotSchedule** có thể là nguyên nhân trực tiếp khiến candidate bị loại.
- **ScheduleAnyway** chỉ ảnh hưởng scoring; nếu Pod vẫn Pending thì cần xem những hard filters khác.
- Nhiều hard constraints kết hợp có thể khiến không node nào phù hợp, dù từng constraint riêng có vẻ hợp lý.
- **minDomains** và các policies eligibility có thể biến đổi phép tính global minimum.

## 18. Các tình huống lỗi thường gặp

| Dấu hiệu | Khả năng | Hướng xác minh |
| --- | --- | --- |
| Pod Pending, Event đề cập topology spread | maxSkew không thỏa ở các eligible domains | Tính count theo domain và kiểm tra hard constraint |
| Có zone trống nhưng Pod vẫn Pending | Zone không đủ resources hoặc bị affinity/taints/PVC chặn | Describe nodes và Pod Events |
| maxSkew=1 vẫn thấy bốn Pod trên node đơn | Chỉ có một eligible domain | Kiểm tra semantics, minDomains, số nodes |
| ScheduleAnyway không phân bố đẹp | Soft scoring không bảo đảm kết quả | Xem capacity, scoring policies và labels |
| Cloud có ba zones nhưng chỉ hai được dùng | Thiếu topologyKey label hoặc một zone không eligible | Node labels, nodeAffinityPolicy, nodeTaintsPolicy |
| minDomains=3, chỉ còn hai zones, Pod Pending | Global minimum được xem là 0 | Đánh giá ưu tiên HA và capacity |
| RollingUpdate không hoàn tất | Old/new Pods, surge, skew hoặc thiếu node | ReplicaSets, rollout, scheduler Events |
| HPA tăng replicas nhưng available không tăng | Pod mới bị scheduling constraints chặn | HPA, Deployment, Pod Pending |
| Hostname cân bằng nhưng tất cả ở cùng zone | Chưa dùng zone constraint | Kiểm tra topology.kubernetes.io/zone |
| Zone cân bằng nhưng hai Pod chung một node | Hostname không được yêu cầu hard | Cân nhắc hostname soft/hard tùy mục tiêu |
| Node mới có mặt nhưng Pod cũ không đổi | Không có rebalance mặc định | Scheduler đặt khi tạo Pod mới |
| Chuyển spread sang soft vẫn Pending | Requests, taints, affinity, volume hoặc quota | Đọc FailedScheduling chi tiết |
| Apply bị API validation từ chối | Field không hợp lệ hoặc tính năng chưa hỗ trợ | Server dry-run, Kubernetes version |
| Kết quả skew khác tính tay | Pod selector sai, eligibility khác, rollout đang chạy | So labels, domains và thời điểm |
| Service không có endpoint Ready dù Pod spread | Ứng dụng/probe/networking lỗi | EndpointSlice, readiness, logs |
| Stateful Pods không thể chạy đa zone | PVC/PV topology hoặc data replication | CSI/StorageClass, PV node affinity |
| Pod mới chạy nhưng latency tăng | Cross-zone traffic/storage hoặc resource contention | Network metrics, traces, node usage |

## 19. Checklist thiết kế trước production

Đánh giá theo các nhóm sau:

**Fault domains và labels**

- Muốn chống lỗi node, zone hay rack?
- TopologyKey là label node thật và có giá trị ổn định?
- Có bao nhiêu eligible domains sau OS/arch, taints và nodeAffinity?
- LabelSelector có chọn đúng Pods của workload, không chọn nhầm worker hoặc release khác?

**Ràng buộc và capacity**

- maxSkew có phù hợp replicas và số domain?
- DoNotSchedule có đáng đánh đổi nguy cơ Pending không?
- minDomains có chủ đích chặn Pod khi thiếu zone không?
- nodeAffinityPolicy và nodeTaintsPolicy có được đặt có chủ đích?
- Pod anti-affinity, resource requests, quotas và PV topology có thể cùng đáp ứng không?

**Rollout và vận hành**

- MaxSurge/MaxUnavailable có đủ capacity ở từng zone?
- HPA/Cluster Autoscaler có thể tăng replicas và nodes đúng domain không?
- Khi mất zone, ưu tiên giữ phân tán hay giữ throughput?
- PDB, readiness, graceful shutdown và Service routing có phù hợp không?
- Có dashboard thống kê Pods theo node/zone, Pending và error rate không?
- Đã thử trên môi trường có topology tương đương và chuẩn bị rollback chưa?
- Cấu hình được cập nhật trong GitOps/Helm/Kustomize là nguồn desired state chưa?
- Đã kiểm tra API version cho minDomains, node policies và matchLabelKeys chưa?

## 20. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “replicas=4 nghĩa bốn node” | Deployment không mặc định một Pod/node |
| “topologyKey chọn Pod” | topologyKey là Node label |
| “labelSelector chọn Node” | labelSelector chọn các Pod được đếm |
| “maxSkew=1 nghĩa mỗi node tối đa một Pod” | Chỉ giới hạn chênh lệch, không cấm nhiều Pod/domain |
| “DoNotSchedule luôn bảo đảm đủ replicas trải đều” | Có thể Pending khi thiếu node hoặc capacity |
| “ScheduleAnyway là ràng buộc cứng với maxSkew” | Nó tham gia scoring và có thể chấp nhận lệch hơn |
| “minDomains=3 sẽ tạo zone thứ ba” | Không tạo hạ tầng, chỉ thay phép tính |
| “nodeAffinityPolicy: Ignore vượt nodeSelector” | Chỉ ảnh hưởng eligible domains, không hard placement |
| “nodeTaintsPolicy: Ignore làm Pod vượt taints” | Không thay tolerations thật |
| “Tất cả node có zone label đều nhận được Pod” | Còn OS/arch, resources, taints, PVC và topology |
| “Thêm node mới làm Pod cũ tự chạy sang” | Spread chỉ xét khi scheduling Pod mới |
| “Chỉ spread hostname đã chống lỗi toàn zone” | Cần tính zone domain nếu yêu cầu multi-zone |
| “PDB trải Pod theo vùng” | PDB quản lý voluntary disruptions, không placement |
| “HPA tạo thêm zone nếu thiếu replicas” | HPA chỉ chỉnh replica target |
| “Service tự route đều theo vùng vì Pod spread” | Service routing có semantics riêng |
| “matchLabelKeys luôn được mọi cluster hỗ trợ” | Cần xác minh phiên bản/tính năng và nhãn Pod |
| “Pod spread đều là ứng dụng stateful HA” | Cần replication, storage và dependency failover |
| “Chỉ có spread mới gây Pending” | Có thể thiếu CPU, taints, affinity, PVC hoặc quota |

## 21. Câu hỏi tự kiểm tra

1. Vì sao Deployment có sáu replicas vẫn có thể đặt tất cả vào một node?
2. **topologyKey** và **labelSelector** chọn những đối tượng nào?
3. Với ba zone có counts **2/1/1**, maxSkew=1, DoNotSchedule, Pod mới có thể đặt zone nào nếu các điều kiện khác đều thỏa?
4. Với counts **2/1/0**, vì sao zone trống là lựa chọn duy nhất theo hard spread trong ví dụ?
5. Vì sao maxSkew=1 không luôn có nghĩa tối đa một Pod mỗi node?
6. Khi nào **DoNotSchedule** có thể gây Pod Pending dù cluster còn CPU?
7. **ScheduleAnyway** khác hard spread ra sao khi zone ít Pod nhất đang thiếu capacity?
8. **minDomains: 3** làm global minimum như thế nào nếu chỉ còn hai eligible zones?
9. Tại sao minDomains không tự tạo node pool hoặc zone?
10. nodeAffinityPolicy Honor ảnh hưởng gì khi Pod chỉ hỗ trợ Linux?
11. nodeTaintsPolicy Honor và Ignore khác nhau ra sao khi một zone chỉ có tainted nodes?
12. Hai constraints, hard zone và soft hostname, ưu tiên và điều kiện bắt buộc là gì?
13. Required podAntiAffinity thể hiện yêu cầu nào mà maxSkew=1 không bảo đảm trong mọi tình huống?
14. Vì sao thêm node mới không tự dịch chuyển các Pod đang Running?
15. Old/new Pod trong RollingUpdate ảnh hưởng phép đếm skew như thế nào?
16. matchLabelKeys với pod-template-hash giúp gì cho việc đếm Pod theo revision, nếu tính năng được hỗ trợ?
17. HPA tăng replicas nhưng Pod mới Pending vì spread; cần kiểm tra cluster autoscaler và node groups thế nào?
18. Vì sao trải đều theo hostname chưa chắc chịu được sự cố toàn zone?
19. Nếu PVC chỉ attach được zone-a, điều gì xảy ra khi hard spread yêu cầu Pod vào zone-b?
20. Những lệnh kubectl nào giúp xác định Pod Pending do topology hay do resources/taints/affinity?
21. Nếu Pod đã trải đều zone nhưng Service vẫn không phục vụ, những thành phần nào cần kiểm tra ngoài placement?
22. Vì sao bài lab không nên tự thay node topology labels/taints để tạo một kết quả đẹp?

**Ghi nhớ:** **TopologySpreadConstraints tác động quyết định đặt Pod mới theo các topology domains xác định từ nhãn Node.** **maxSkew** kiểm soát độ lệch, **DoNotSchedule** là ràng buộc cứng còn **ScheduleAnyway** là ưu tiên mềm; **minDomains** và các eligibility policies thay cách tính khi thiếu domain. Luôn kiểm tra **Pod selector, Node/zone labels, requests, affinity, taints, volume topology, rollout, HPA và Events**. Phân tán Pod giúp giảm rủi ro tập trung nhưng không thay thế thiết kế HA toàn hệ thống.
