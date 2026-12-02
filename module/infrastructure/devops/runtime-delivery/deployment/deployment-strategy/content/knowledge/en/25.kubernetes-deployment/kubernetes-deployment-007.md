# Hiểu phạm vi PodDisruptionBudget và phân biệt với giới hạn của Rolling Update

> **Phạm vi bài học:** Triển khai Kubernetes trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học giải thích PodDisruptionBudget (PDB) bảo vệ workload trước các voluntary disruption thông qua Eviction API, đồng thời phân biệt PDB với các tham số RollingUpdate của Deployment như maxUnavailable và maxSurge. Người học thực hành cấu hình PDB, quan sát trạng thái disruptionsAllowed, mô phỏng node drain, phối hợp bảo trì node với rollout và xác minh giới hạn thực tế của từng cơ chế.

## 1. Vì sao cần PodDisruptionBudget?

Một ứng dụng chạy nhiều Pod có thể vẫn bị gián đoạn khi cluster cần bảo trì node, nâng cấp hạ tầng hoặc di chuyển workload. Nếu đồng thời evict quá nhiều Pod, số replica sẵn sàng có thể giảm xuống dưới mức ứng dụng cần để phục vụ traffic.

PodDisruptionBudget (PDB) đặt ra ngân sách cho số Pod có thể bị gián đoạn thông qua Kubernetes Eviction API trong một thời điểm. PDB giúp các thao tác bảo trì có kiểm soát tôn trọng mức sẵn sàng tối thiểu mà workload yêu cầu.

Ví dụ checkout chạy ba replica. Nếu ứng dụng cần ít nhất hai Pod Ready, PDB có thể yêu cầu giữ tối thiểu hai Pod healthy trong lúc node được drain:

~~~text
Trước khi bảo trì:
  checkout-1  Ready
  checkout-2  Ready
  checkout-3  Ready
  PDB: minAvailable = 2
  disruptionsAllowed = 1

Evict checkout-1:
  checkout-1  Terminating
  checkout-2  Ready
  checkout-3  Ready
  PDB: disruptionsAllowed = 0

Pod thay thế được tạo và Ready:
  checkout-2  Ready
  checkout-3  Ready
  checkout-4  Ready
  PDB: disruptionsAllowed = 1

Có thể tiếp tục evict một Pod khác.
~~~

PDB không tự tạo Pod thay thế, không bảo đảm Pod mới schedule thành công và không quyết định cách Deployment thay phiên bản. Nó là một cổng kiểm soát eviction dựa trên trạng thái healthy hiện tại và ngân sách đã khai báo.

## 2. Voluntary disruption và involuntary disruption

Muốn hiểu đúng PDB, trước tiên phải phân biệt hai loại gián đoạn.

| Loại | Ví dụ | PDB có ngăn được không? |
| --- | --- | --- |
| **Voluntary disruption** | Node drain có chủ đích, công cụ di chuyển Pod qua Eviction API và thao tác bảo trì dùng eviction | PDB có thể từ chối hoặc trì hoãn eviction qua Eviction API khi ngân sách không còn |
| **Involuntary disruption** | Node crash, mất điện, kernel panic, lỗi phần cứng, Pod bị OOMKilled hoặc process crash | PDB không thể ngăn sự cố xảy ra |

Involuntary disruption vẫn làm giảm số Pod healthy và do đó làm giảm ngân sách cho các voluntary disruption tiếp theo. Ví dụ PDB yêu cầu hai Pod healthy trong khi chỉ còn hai Pod Ready; nếu một node bất ngờ mất, PDB không cứu được Pod đã mất. Khi đó disruptionsAllowed thường về 0 và node drain khác sẽ phải chờ.

### 2.1. Những thao tác thường dùng Eviction API

- kubectl drain thường yêu cầu eviction cho Pod trên node.
- Một số công cụ bảo trì node và cluster autoscaler sử dụng Eviction API.
- Các automation chủ động di chuyển workload có thể dùng Eviction API.

Khi ngân sách không đủ, API có thể trả lỗi từ chối eviction và công cụ sẽ chờ hoặc thử lại theo policy.

### 2.2. Những thao tác không được PDB bảo vệ

PDB không phải bộ lọc cho mọi cách Pod biến mất. Ví dụ:

- Deployment controller thay Pod trong một Rolling Update.
- ReplicaSet controller scale down Pod.
- Người vận hành xóa Pod trực tiếp bằng delete thay vì eviction.
- Node hoặc process gặp sự cố ngoài ý muốn.

Vì vậy, không dùng PDB như một giới hạn tổng quát cho số Pod có thể unavailable trong cluster. Cần xác định chính xác đường đi của thao tác.

## 3. PDB hoạt động qua Eviction API như thế nào?

Khi một client yêu cầu eviction:

1. Kubernetes xác định Pod được yêu cầu evict.
2. API server kiểm tra Pod có thuộc phạm vi PDB nào không.
3. Nếu có PDB, hệ thống xem trạng thái ngân sách hiện tại.
4. Nếu còn ngân sách, eviction được chấp nhận.
5. Nếu không còn ngân sách, eviction bị từ chối và client có thể chờ/thử lại.
6. Workload controller tạo Pod thay thế theo desired replicas.
7. Khi Pod thay thế Ready và PDB status được cập nhật, ngân sách có thể tăng trở lại.

~~~text
Operator / kubectl drain
          |
          v
      Eviction API
          |
          v
   PDB admission check
          |
       +--+--+
       |     |
   Budget   No budget
   remains  available
       |     |
       v     v
   Accept   Reject / wait
       |
       v
   Pod eviction
       |
       v
   Deployment / ReplicaSet
   creates replacement
       |
       v
   New Pod becomes Ready
       |
       v
   PDB budget recalculated
~~~

PDB kiểm tra ngân sách tại thời điểm eviction. Nó không giữ một khóa độc quyền cho toàn bộ quy trình bảo trì và không bảo đảm mọi node sẽ có đủ capacity để schedule Pod thay thế.

## 4. Hai cách khai báo ngân sách: minAvailable và maxUnavailable

PDB cho phép khai báo một trong hai trường:

- **minAvailable:** số lượng hoặc tỷ lệ Pod tối thiểu cần healthy.
- **maxUnavailable:** số lượng hoặc tỷ lệ Pod tối đa có thể unavailable do voluntary disruption.

Không khai báo đồng thời cả hai trong cùng một PDB.

Ví dụ với ba replica:

| Cấu hình | Ý nghĩa |
| --- | --- |
| minAvailable: 2 | Phải giữ ít nhất hai Pod healthy |
| maxUnavailable: 1 | Cho phép tối đa một Pod unavailable do disruption |
| minAvailable: 3 | Không cho phép voluntary disruption nếu chỉ có đúng ba Pod healthy |
| maxUnavailable: 0 | Không cho phép Pod nào bị voluntary disruption |

### 4.1. Chọn theo mức sẵn sàng nghiệp vụ

Nếu service cần ít nhất hai replica để chịu tải, minAvailable: 2 là cách diễn đạt trực tiếp. Nếu muốn cho phép một Pod bị gián đoạn trong mọi tình huống, maxUnavailable: 1 có thể dễ hiểu hơn.

Không chọn giá trị chỉ dựa trên số replica. Hãy xét capacity còn lại, traffic peak, dependency, topology và thời gian khởi động Pod mới.

### 4.2. Cẩn trọng với tỷ lệ phần trăm

PDB hỗ trợ giá trị phần trăm. Kubernetes làm tròn số lượng cần giữ hoặc số lượng được phép gián đoạn theo quy tắc của từng trường. Với workload nhỏ, một tỷ lệ có thể tạo ra số Pod nguyên khác kỳ vọng.

Ví dụ ba replica và ngưỡng 50% không có nghĩa là cho phép đúng nửa Pod. Khi dạy hoặc vận hành workload nhỏ, dùng số nguyên thường dễ kiểm tra hơn. Nếu dùng phần trăm, hãy tính số Pod hiệu dụng và quan sát status thực tế.

## 5. Đọc trạng thái PDB: disruptionsAllowed

PDB status cung cấp thông tin để biết hiện tại có thể evict thêm Pod hay không.

| Trường | Ý nghĩa |
| --- | --- |
| expectedPods | Số Pod dự kiến thuộc workload được PDB theo dõi |
| currentHealthy | Số Pod hiện healthy theo điều kiện readiness |
| desiredHealthy | Số Pod cần healthy theo cấu hình PDB |
| disruptionsAllowed | Số voluntary disruption còn được phép |
| observedGeneration | Generation của spec mà controller đã quan sát |
| disruptedPods | Pod đã được ghi nhận đang trong quá trình disruption |

Về trực giác, ngân sách còn lại tương ứng với phần healthy vượt trên mức cần giữ. Nếu currentHealthy bằng desiredHealthy, disruptionsAllowed là 0.

Ví dụ:

~~~yaml
status:
  observedGeneration: 4
  expectedPods: 3
  currentHealthy: 3
  desiredHealthy: 2
  disruptionsAllowed: 1
~~~

Sau khi một Pod được evict và hai Pod còn lại Ready:

~~~yaml
status:
  expectedPods: 3
  currentHealthy: 2
  desiredHealthy: 2
  disruptionsAllowed: 0
~~~

Khi Pod thay thế được tạo và trở thành Ready, currentHealthy có thể tăng lại và ngân sách được tính lại.

Không chỉ nhìn vào spec. Một PDB khai báo minAvailable: 2 nhưng currentHealthy chỉ có 1 thì không có ngân sách để evict thêm.

## 6. Ví dụ cấu hình PDB cho Deployment

Giả sử checkout có ba replica và cần ít nhất hai Pod Ready khi bảo trì node.

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-pdb
  namespace: production
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: checkout
~~~

Deployment phải gắn label tương ứng trên Pod template:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 1
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:2.4.1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 2
~~~

Trong ví dụ này:

- PDB chọn các Pod có label app: checkout trong namespace production.
- Deployment tạo ba replica.
- PDB minAvailable: 2 bảo vệ voluntary eviction qua Eviction API.
- Deployment maxUnavailable: 1 và maxSurge: 1 điều khiển Rolling Update.
- Readiness probe ảnh hưởng việc Pod được tính là healthy trong PDB.

Hai nhóm trường có mục đích khác nhau dù con số có thể trùng nhau.

### 6.1. Selector phải khớp đúng Pod

Selector của PDB phải chọn đúng tập Pod thuộc workload. Nếu selector không khớp, PDB không bảo vệ Pod mong muốn. Nếu selector quá rộng, PDB có thể gộp nhiều workload và tạo ngân sách khó dự đoán.

Với policy/v1, selector rỗng chọn tất cả Pod trong namespace. Không để selector rỗng ngoài ý muốn. Tránh để nhiều PDB cùng chọn một Pod vì eviction có thể bị từ chối và việc bảo trì trở nên khó dự đoán.

### 6.2. PDB không tạo replica

Nếu Deployment replicas là 3 nhưng chỉ có hai Pod Ready, PDB minAvailable: 2 sẽ có disruptionsAllowed bằng 0. PDB không tự scale Deployment lên bốn replica để tạo thêm ngân sách.

Muốn có dư capacity, cần điều chỉnh replicas, HPA minReplicas, tài nguyên cluster và topology placement.

## 7. Phân biệt PDB với maxUnavailable và maxSurge của Rolling Update

Đây là điểm cốt lõi của bài học.

**PDB và Deployment RollingUpdate là hai cơ chế độc lập:**

- PDB điều khiển voluntary eviction thông qua Eviction API.
- Deployment strategy điều khiển cách Deployment controller thay Pod khi Pod template thay đổi.

| Thuộc tính | PDB | Deployment RollingUpdate |
| --- | --- | --- |
| Mục đích | Giới hạn disruption qua Eviction API | Điều khiển tốc độ và mức unavailable trong rollout |
| Trường chính | minAvailable hoặc maxUnavailable | maxUnavailable và maxSurge |
| Áp dụng khi | Node drain/eviction được PDB bảo vệ | Thay image, Pod template hoặc rollout revision |
| Controller/đường xử lý | API server kiểm tra eviction budget | Deployment controller quản lý ReplicaSet |
| Có chặn Rolling Update không? | Không | Chính là cơ chế điều khiển Rolling Update |
| Có chặn node drain không? | Có thể chặn/trì hoãn nếu hết budget | Không thay thế PDB |
| Có bảo vệ direct Pod delete không? | Không | Không |
| Có bảo đảm Pod mới schedule được không? | Không | Không |

### 7.1. maxUnavailable trong Deployment

maxUnavailable xác định số Pod tối đa có thể unavailable trong quá trình Rolling Update so với số replica mong muốn, theo quy tắc của Deployment controller.

Với replicas: 4 và maxUnavailable: 1, controller có thể cho phép rollout tiến triển khi tối thiểu ba Pod còn available, tùy trạng thái rollout và readiness.

Nếu khai báo phần trăm, maxUnavailable của Deployment được làm tròn xuống. Giá trị mặc định của Deployment RollingUpdate thường là 25% nếu không chỉ định.

### 7.2. maxSurge trong Deployment

maxSurge xác định số Pod bổ sung tối đa có thể được tạo vượt trên desired replicas trong rollout.

Với replicas: 4 và maxSurge: 1, controller có thể tạo tối đa một Pod vượt số replica mong muốn trong quá trình cập nhật. Với phần trăm, maxSurge được làm tròn lên.

Nếu maxUnavailable bằng 0, maxSurge phải lớn hơn 0 để Deployment có thể tạo Pod mới trước khi loại Pod cũ.

### 7.3. Deployment controller không dùng PDB làm giới hạn rollout

Khi Deployment thực hiện Rolling Update, controller thay đổi số replica giữa các ReplicaSet theo maxSurge/maxUnavailable. PDB không được dùng để điều khiển quá trình rollout này.

Do đó, không thể đặt PDB minAvailable: 3 rồi kỳ vọng Deployment với ba replica sẽ không bao giờ làm giảm số Pod available trong lúc rollout. Nếu cần kiểm soát rollout, cấu hình strategy của Deployment và readiness; PDB dành cho đường eviction.

### 7.4. Hai cơ chế có thể cùng ảnh hưởng một workload

Giả sử:

- Deployment có bốn replica.
- RollingUpdate maxUnavailable: 1.
- PDB minAvailable: 3.

Trong rollout, Deployment controller có thể giảm số Pod available xuống ba theo chiến lược của nó. Nếu đồng thời một node drain yêu cầu evict thêm Pod, PDB có thể thấy currentHealthy bằng desiredHealthy và từ chối eviction.

Đây là hành vi phối hợp giữa hai cơ chế, không phải PDB chặn rollout.

## 8. Ví dụ số: bốn replica và một node cần bảo trì

Giả sử checkout có bốn replica, tất cả Ready:

| Thời điểm | Pod Ready | PDB minAvailable | disruptionsAllowed |
| --- | ---: | ---: | ---: |
| Ban đầu | 4 | 3 | 1 |
| Evict một Pod | 3 | 3 | 0 |
| Pod thay thế chưa Ready | 3 | 3 | 0 |
| Pod thay thế Ready | 4 | 3 | 1 |
| Evict Pod thứ hai | 3 | 3 | 0 |

Nếu Pod thay thế không thể schedule vì thiếu CPU hoặc memory, disruptionsAllowed có thể ở 0 trong thời gian dài. Node drain có thể bị chặn cho đến khi Pod healthy trở lại hoặc operator thay đổi kế hoạch.

Bây giờ xét Deployment RollingUpdate maxUnavailable: 1. Khi rollout, Deployment controller cũng có thể duy trì tối thiểu ba Pod available. Nếu rollout đang ở trạng thái chỉ còn ba Pod healthy, node drain không còn ngân sách PDB để evict thêm Pod.

Vì vậy, nên tránh đồng thời thực hiện rollout và bảo trì node trên cùng workload nếu capacity chỉ vừa đủ. Nếu phải thực hiện song song, cần lập kế hoạch ngân sách disruption tổng hợp và theo dõi actual healthy count.

## 9. PDB và kubectl drain

kubectl drain đánh dấu node không còn nhận Pod mới, sau đó yêu cầu eviction các Pod phù hợp trên node. Theo mặc định, thao tác drain sử dụng Eviction API nên tôn trọng PDB.

Ví dụ kiểm tra trước:

~~~bash
kubectl get pdb -n production
kubectl describe pdb checkout-pdb -n production
kubectl get pods -n production -l app=checkout -o wide
kubectl get nodes
~~~

Thực hiện drain trong maintenance window đã được phê duyệt:

~~~bash
kubectl drain worker-node-1 --ignore-daemonsets --timeout=10m
~~~

Nếu PDB không còn ngân sách, drain có thể chờ hoặc timeout. Đây là tín hiệu cần kiểm tra workload health, replica count, node placement và khả năng schedule Pod thay thế.

Sau khi bảo trì node hoàn tất:

~~~bash
kubectl uncordon worker-node-1
~~~

### 9.1. Không vội bypass PDB

Một số tùy chọn của công cụ có thể bỏ qua Eviction API và xóa Pod theo đường khác, khiến PDB không còn bảo vệ thao tác đó. Chỉ dùng cách bypass khi có quyết định vận hành rõ, đã đánh giá downtime và blast radius.

Không bypass chỉ để làm lệnh drain kết thúc nhanh. Nếu ngân sách bằng 0, tìm nguyên nhân: Pod chưa Ready, replica thiếu, workload selector sai, node khác đã mất hoặc cluster không còn capacity.

### 9.2. Drain không đảm bảo di chuyển thành công

Eviction được chấp nhận chỉ cho phép Pod bị dừng. Pod thay thế vẫn có thể Pending do:

- Không đủ CPU/memory.
- Node selector/affinity không còn node phù hợp.
- Taint/toleration không tương thích.
- PVC hoặc topology constraint.
- Image pull/secret lỗi.
- Readiness không đạt.
- Zone/region không còn capacity.

PDB không phải bộ lập lịch và không kiểm tra đầy đủ mọi điều kiện phục hồi.

## 10. Readiness ảnh hưởng trực tiếp đến ngân sách

PDB dựa trên trạng thái healthy của Pod, thường gắn với điều kiện Ready. Readiness probe vì vậy ảnh hưởng trực tiếp đến disruptionsAllowed.

### 10.1. Readiness quá lỏng

Nếu readiness trả thành công trước khi ứng dụng nạp config, warm cache hoặc kết nối dependency, Pod có thể được tính healthy dù chưa phục vụ ổn định. PDB có thể cho phép evict Pod khác quá sớm.

### 10.2. Readiness quá chặt

Nếu readiness kiểm tra mọi dependency tạm thời và fail liên tục, Pod có thể bị xem là unavailable dù vẫn xử lý được phần lớn request. PDB sẽ giữ ngân sách ở mức thấp và drain bị chặn.

### 10.3. Readiness cần phản ánh khả năng nhận traffic

Thiết kế readiness dựa trên khả năng phục vụ request thật: config hợp lệ, server sẵn sàng, dependency bắt buộc có thể dùng và ứng dụng không ở trạng thái draining. Không dùng liveness để thay readiness.

### 10.4. Unhealthy Pod eviction policy

PDB có trường unhealthyPodEvictionPolicy để xác định cách xử lý Pod không healthy khi eviction được yêu cầu. Giá trị thường gặp:

- IfHealthyBudget: hành vi mặc định, chỉ cho phép eviction Pod unhealthy khi ứng dụng vẫn đáp ứng ngân sách healthy.
- AlwaysAllow: cho phép evict Pod unhealthy ngay cả khi ngân sách không đạt, giúp node drain không bị kẹt vì Pod vốn đã không phục vụ.

Ví dụ tùy chọn:

~~~yaml
spec:
  minAvailable: 2
  unhealthyPodEvictionPolicy: AlwaysAllow
  selector:
    matchLabels:
      app: checkout
~~~

Chỉ sử dụng nếu cluster version/API hỗ trợ và policy phù hợp với workload. AlwaysAllow không có nghĩa được phép evict tùy tiện Pod healthy; nó điều chỉnh cách xử lý Pod unhealthy. Kiểm tra hành vi thực tế trong môi trường thử nghiệm trước khi áp dụng.

## 11. PDB không thay thế high availability và capacity planning

PDB chỉ giới hạn một số voluntary eviction. Để duy trì service khi node được bảo trì, cần có đủ replica và khả năng đặt Pod ở các node khác.

Các biện pháp phối hợp:

- Chạy nhiều replica hơn mức tối thiểu phục vụ traffic.
- Phân bố Pod trên nhiều node.
- Dùng topologySpreadConstraints hoặc pod anti-affinity phù hợp.
- Phân tán qua nhiều zone nếu kiến trúc hỗ trợ.
- Giữ capacity dự phòng cho Pod surge và Pod thay thế.
- Thiết lập HPA minReplicas phù hợp với maintenance.
- Kiểm tra requests/limits để scheduler có thể đặt Pod mới.
- Có readiness và graceful termination.
- Kiểm tra PVC, local storage và dependency có stateful constraint.

Một PDB minAvailable: 2 không giúp nếu cả ba replica nằm trên cùng node. Node đó mất sẽ làm cả ba Pod mất cùng lúc; PDB không thể ngăn node crash.

### 11.1. PDB và topology spread

Topology spread giúp phân bố Pod, PDB đặt ngân sách eviction. Hai cơ chế bổ sung nhau:

~~~text
Zone A              Zone B              Zone C
-------             -------             -------
checkout-1          checkout-2          checkout-3
checkout-4          checkout-5          checkout-6

PDB minAvailable = 4
Một node/zone được bảo trì:
  - Eviction chỉ được chấp nhận khi còn budget
  - Pod thay thế cần schedule ở topology phù hợp
  - Không có capacity thì rollout/drain có thể chờ
~~~

Không đặt topology constraint quá chặt khiến Pod thay thế không thể schedule khi một zone đang bảo trì.

### 11.2. PDB không bảo đảm capacity khi scale down

HPA/ReplicaSet/Deployment controller thay đổi desired replicas theo cơ chế riêng. PDB không phải giới hạn chung cho mọi scale-down do workload controller. Đặt HPA minReplicas và scale-down behavior phù hợp nếu cần giữ capacity trong maintenance window.

## 12. Phối hợp PDB với Rolling Update

Một quy trình release an toàn cần cấu hình cả hai lớp:

1. PDB xác định ngân sách cho node maintenance/eviction.
2. Deployment RollingUpdate xác định maxUnavailable/maxSurge.
3. Readiness chỉ báo Ready khi Pod phục vụ được.
4. Resource requests đủ để Pod surge và replacement được schedule.
5. Rollout theo dõi health và dừng khi progress không đạt.
6. Node maintenance tránh chồng lên rollout nếu capacity không đủ.
7. Sau rollout, xác nhận PDB status và replica availability.

Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:2.4.1
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-pdb
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: checkout
~~~

Với bốn replica, maxUnavailable: 0 yêu cầu Deployment tạo Pod surge và chờ Pod mới available trước khi giảm Pod cũ. PDB minAvailable: 3 vẫn bảo vệ eviction qua Eviction API. Nếu không đủ capacity cho Pod surge, rollout có thể bị kẹt dù PDB không có vấn đề.

## 13. Tác động khi PDB quá chặt hoặc quá lỏng

| Thiết kế | Kết quả | Rủi ro |
| --- | --- | --- |
| minAvailable bằng replicas | Không còn ngân sách eviction khi tất cả Pod healthy | Node drain/upgrade có thể bị chặn |
| minAvailable thấp hơn nhu cầu tải | Evict nhiều Pod cùng lúc | Latency/error tăng hoặc service quá tải |
| maxUnavailable quá lớn | Bảo trì nhanh hơn | Nhiều Pod có thể cùng unavailable |
| replicas quá ít | Ít hoặc không có budget | Maintenance chậm, không có redundancy |
| selector không khớp | Pod không được bảo vệ | Eviction không bị giới hạn như dự kiến |
| selector quá rộng | Gộp nhiều workload | Một workload làm ngân sách của workload khác khó dự đoán |
| readiness sai | PDB tính healthy sai | Eviction được cho phép hoặc bị chặn không đúng |
| thiếu capacity | Pod thay thế Pending | Drain bị chờ dù eviction ban đầu hợp lệ |
| PDB overlap | Eviction có thể bị từ chối | Bảo trì khó dự đoán |

### 13.1. Một replica và PDB minAvailable: 1

Với một replica, minAvailable: 1 khiến disruptionsAllowed bằng 0 khi Pod healthy. Node drain có thể không hoàn tất cho đến khi PDB được thay đổi hoặc có chiến lược downtime được chấp nhận.

Đây không nhất thiết là cấu hình sai: nó biểu đạt rằng ứng dụng không chấp nhận voluntary downtime. Nhưng nếu workload chỉ có một replica, đội vận hành cần kế hoạch nâng cấp riêng hoặc tăng replica trước maintenance.

### 13.2. PDB quá lỏng

Nếu ứng dụng cần ba Pod để chịu peak traffic nhưng PDB chỉ yêu cầu một Pod healthy, eviction vẫn có thể được chấp nhận trong khi service mất capacity. PDB phải dựa trên capacity thực tế và SLO, không chỉ số Pod tối thiểu để process còn sống.

## 14. Quan sát PDB và chẩn đoán drain bị chặn

Các lệnh hữu ích:

~~~bash
kubectl get pdb -A
kubectl describe pdb checkout-pdb -n production
kubectl get pdb checkout-pdb -n production -o yaml
kubectl get pods -n production -l app=checkout -o wide
kubectl get deployment checkout -n production
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Khi drain bị chặn, kiểm tra theo thứ tự:

1. PDB nào chọn Pod đang bị evict?
2. disruptionsAllowed hiện là bao nhiêu?
3. currentHealthy và desiredHealthy có đúng kỳ vọng?
4. Pod nào NotReady hoặc terminating?
5. Có node/zone khác mất capacity không?
6. Pod replacement có Pending do scheduling constraint?
7. Có rollout đang chạy đồng thời không?
8. Có nhiều PDB cùng chọn một Pod không?
9. unhealthyPodEvictionPolicy có phù hợp không?
10. Drain có timeout hoặc dùng tùy chọn bypass không?

### 14.1. Alert cần theo dõi

| Tín hiệu | Ý nghĩa |
| --- | --- |
| PDB disruptionsAllowed = 0 | Không còn ngân sách voluntary disruption |
| PDB currentHealthy dưới desiredHealthy | Workload đang thiếu mức healthy mong muốn |
| Pod Pending lâu | Không có capacity hoặc constraint không phù hợp |
| Pod NotReady tăng | Readiness/dependency/startup có vấn đề |
| Drain duration tăng | Bảo trì bị chặn hoặc replacement chậm |
| Deployment unavailable replicas tăng | Rollout hoặc workload health suy giảm |
| Node NotReady | Involuntary disruption có thể đã xảy ra |
| Restart/OOM tăng | Lỗi ứng dụng/tài nguyên ảnh hưởng PDB |

Không alert chỉ vì disruptionsAllowed bằng 0 trong mọi trường hợp. Đây có thể là trạng thái bình thường khi service đang ở đúng mức minAvailable. Alert nên xét thời gian, maintenance state và tác động thực tế.

## 15. Runbook bảo trì node có PDB

### Trước maintenance

- Liệt kê workload trên node.
- Kiểm tra PDB áp dụng cho từng workload.
- Kiểm tra disruptionsAllowed và currentHealthy.
- Xác nhận Deployment rollout không đang chạy.
- Xác nhận replicas và HPA minReplicas đủ.
- Kiểm tra Pod spread qua node/zone.
- Xác nhận cluster còn capacity cho replacement.
- Kiểm tra readiness và startup duration.
- Thông báo change window và owner.

### Trong maintenance

1. Cordon node để không schedule Pod mới lên đó.
2. Drain node qua Eviction API.
3. Nếu PDB từ chối eviction, kiểm tra healthy count và budget.
4. Chờ Pod replacement Ready trước khi tiếp tục nếu cần.
5. Theo dõi error rate, latency và business SLI.
6. Dừng maintenance nếu workload xuống dưới safety threshold.
7. Không bypass PDB nếu chưa có quyết định rủi ro được chấp thuận.

### Sau maintenance

- Xác nhận Pod đã được schedule và Ready.
- Xác nhận node đã được uncordon khi phù hợp.
- Kiểm tra PDB status và disruptionsAllowed.
- Kiểm tra Deployment available replicas.
- Kiểm tra metric/error/latency và dependency.
- Ghi drain duration và sự cố gặp phải.
- Cập nhật PDB/capacity nếu ngân sách thực tế không đáp ứng.

## 16. Runbook rollout ứng dụng và phân biệt PDB

Trước khi cập nhật Deployment:

- Kiểm tra replicas, maxUnavailable và maxSurge.
- Kiểm tra PDB nhưng hiểu rằng PDB không điều khiển rollout.
- Đảm bảo đủ CPU/memory cho maxSurge.
- Kiểm tra readiness, startup và graceful shutdown.
- Kiểm tra node maintenance không diễn ra đồng thời.
- Xác nhận rollback artifact và data compatibility.

Trong rollout:

- Theo dõi rollout status và available replicas.
- Quan sát Pod version và readiness.
- Theo dõi PDB status để chuẩn bị cho các voluntary disruption khác.
- Dừng rollout theo policy nếu health gate fail.
- Không kỳ vọng PDB ngăn Deployment controller thay Pod.

Sau rollout:

- Xác nhận tất cả Pod ở version mong muốn.
- Xác nhận số replica Ready.
- Xác nhận PDB selector vẫn khớp.
- Xác nhận PDB status đã ổn định.
- Chỉ bắt đầu node maintenance khi có đủ budget và capacity.

## 17. Bài thực hành: kiểm chứng PDB không phải maxUnavailable của Rolling Update

### Mục tiêu

- Tạo Deployment ba replica.
- Tạo PDB minAvailable: 2.
- Quan sát disruptionsAllowed.
- Thực hiện node drain trong namespace thử nghiệm.
- So sánh PDB với maxUnavailable/maxSurge của Deployment.
- Mô phỏng rollout và maintenance đồng thời.
- Chẩn đoán drain bị chặn do Pod NotReady hoặc thiếu capacity.

### Điều kiện lab

- Kubernetes cluster thử nghiệm có ít nhất hai worker node.
- Namespace riêng, ví dụ pdb-lab.
- Deployment stateless có ba replica.
- Readiness probe hoạt động.
- PDB policy/v1.
- Quyền cordon/drain node trong cluster lab.
- Không chạy thao tác drain trên production.

### Thực hành A — Tạo workload và PDB

1. Deploy checkout với replicas: 3.
2. Đảm bảo Pod template có label app: checkout.
3. Tạo PDB minAvailable: 2.
4. Chờ cả ba Pod Ready.
5. Chạy kubectl describe pdb.
6. Ghi expectedPods, currentHealthy, desiredHealthy và disruptionsAllowed.

### Thực hành B — Drain một node

1. Xem Pod nào đang nằm trên worker node.
2. Chọn node trong cluster lab có Pod checkout.
3. Chạy drain theo maintenance procedure.
4. Quan sát eviction có được chấp nhận không.
5. Quan sát ReplicaSet tạo Pod thay thế.
6. Chờ Pod mới Ready.
7. Kiểm tra PDB budget phục hồi.
8. Uncordon node sau khi lab kết thúc nếu cần.

### Thực hành C — So sánh với Rolling Update

1. Cấu hình Deployment maxUnavailable: 1 và maxSurge: 1.
2. Thay image sang version mới.
3. Quan sát số Pod old/new và available.
4. Ghi nhận Deployment controller điều khiển rollout theo strategy.
5. Xác nhận PDB không phải cơ chế giới hạn số Pod thay trong rollout.
6. Đổi PDB minAvailable và quan sát tác động lên node drain, không suy diễn rằng rollout cũng bị giới hạn theo PDB.

### Thực hành D — Drain khi không còn budget

1. Giữ ba replica với minAvailable: 3.
2. Xác nhận disruptionsAllowed bằng 0.
3. Thử drain node trong lab.
4. Quan sát eviction bị từ chối hoặc drain chờ.
5. Kiểm tra nguyên nhân và điều chỉnh PDB theo availability requirement.
6. Không bypass budget chỉ để hoàn thành bài thực hành.

### Thực hành E — Pod unhealthy và thiếu capacity

1. Mô phỏng một Pod NotReady.
2. Quan sát currentHealthy và disruptionsAllowed.
3. Thử drain node chứa Pod unhealthy.
4. Nếu cluster hỗ trợ, kiểm tra hành vi unhealthyPodEvictionPolicy theo từng policy trong namespace lab.
5. Tạo tình huống Pod replacement Pending do thiếu capacity.
6. Quan sát drain không thể tiến triển dù eviction trước đó được chấp nhận.
7. Khôi phục capacity và xác minh PDB status.

### Nhật ký lab

| Tình huống | Replicas | PDB | Deployment strategy | Kết quả cần quan sát |
| --- | ---: | --- | --- | --- |
| Baseline | 3 Ready | minAvailable: 2 | maxUnavailable: 1 | disruptionsAllowed thường là 1 |
| Drain một Pod | 2 Ready | minAvailable: 2 | Không đổi | disruptionsAllowed = 0 |
| Replacement Ready | 3 Ready | minAvailable: 2 | Không đổi | Budget phục hồi |
| PDB chặt | 3 Ready | minAvailable: 3 | Không đổi | Drain bị chặn |
| Rolling Update | 3 desired | minAvailable: 2 | maxUnavailable: 1, maxSurge: 1 | Deployment controller quản lý rollout |
| Pod unhealthy | 2 healthy | minAvailable: 2 | Không đổi | Không còn budget |
| Thiếu capacity | 2 healthy + 1 Pending | minAvailable: 2 | Không đổi | Replacement chưa khôi phục budget |

Các trạng thái là ví dụ. Ghi Pod name, node, version, PDB status, Deployment revision, event và timestamp để tái lập.

## 18. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Nghĩ PDB điều khiển Rolling Update | Rollout có thể vẫn thay Pod theo Deployment strategy | Cấu hình maxUnavailable/maxSurge riêng |
| Nghĩ PDB ngăn mọi Pod deletion | Direct delete hoặc controller action có thể không qua Eviction API | Hiểu đúng đường eviction |
| Đặt minAvailable bằng toàn bộ replicas | Node drain bị chặn | Chọn budget theo maintenance và availability |
| Đặt budget quá thấp | Service thiếu capacity khi bảo trì | Tính theo traffic/SLO và replica |
| Selector không khớp Pod | Workload không được bảo vệ | Đối chiếu selector với Pod template labels |
| Selector PDB rỗng trong policy/v1 | PDB chọn toàn bộ Pod trong namespace | Khai báo selector cụ thể |
| Nhiều PDB chọn cùng Pod | Eviction có thể bị từ chối | Tránh selector overlap |
| Readiness báo Ready quá sớm | PDB tính Pod chưa phục vụ là healthy | Readiness phản ánh khả năng nhận traffic |
| Chỉ dựa vào PDB để bảo đảm HA | Node crash vẫn làm mất nhiều replica | Spread, capacity và multi-zone |
| Không dự trù maxSurge capacity | Pod mới Pending, rollout bị kẹt | Capacity planning |
| Drain đồng thời rollout | Hai cơ chế cùng làm giảm healthy count | Serialize maintenance và release khi cần |
| Bypass PDB để drain nhanh | Có thể gây downtime | Chỉ bypass theo quyết định khẩn cấp |
| Không kiểm tra disruptionsAllowed | Không biết lý do drain chờ | Describe PDB và xem currentHealthy |
| Coi Pod replacement được tạo là đã phục hồi | Pod có thể Pending/NotReady | Chờ Pod Ready và kiểm tra SLI |

## 19. Tự kiểm tra kiến thức

1. PDB bảo vệ loại disruption nào?
2. Vì sao PDB không ngăn được node crash hoặc Pod OOMKilled?
3. PDB kiểm tra eviction qua API nào?
4. Phân biệt minAvailable của PDB và maxUnavailable của Deployment.
5. maxSurge điều khiển điều gì trong Rolling Update?
6. Vì sao Deployment controller có thể thay Pod dù PDB minAvailable đang được khai báo?
7. Nếu ba Pod đều Ready và PDB minAvailable là 2, disruptionsAllowed thường là bao nhiêu?
8. Điều gì xảy ra khi một Pod bị evict và chỉ còn hai Pod Ready?
9. Vì sao PDB không bảo đảm Pod thay thế schedule được?
10. Readiness probe ảnh hưởng PDB như thế nào?
11. Vì sao selector rỗng trong policy/v1 cần được tránh?
12. Khi node drain bị chặn, cần kiểm tra những trường status nào?
13. Vì sao không nên drain node đồng thời với Rolling Update khi capacity sát ngưỡng?
14. Khi nào một PDB minAvailable bằng replicas là hợp lý?

**Gợi ý đối chiếu:** (1) voluntary eviction qua Eviction API; (2) PDB không điều khiển sự cố involuntary; (3) Eviction API; (4) minAvailable/maxUnavailable của PDB áp dụng cho eviction, còn Deployment maxUnavailable điều khiển rollout; (5) số Pod surge được tạo vượt desired replicas; (6) Deployment controller quản lý ReplicaSet theo strategy và không dùng PDB làm rollout gate; (7) một; (8) disruptionsAllowed về 0; (9) scheduler còn phụ thuộc capacity, affinity, taint, PVC và topology; (10) Pod Ready được tính vào currentHealthy; (11) policy/v1 selector rỗng chọn mọi Pod trong namespace; (12) currentHealthy, desiredHealthy, expectedPods, disruptionsAllowed và observedGeneration; (13) hai cơ chế có thể cùng làm giảm healthy count và khiến drain bị chặn hoặc capacity suy giảm; (14) khi không chấp nhận voluntary downtime và có kế hoạch maintenance riêng.

---

**Nguyên tắc vận hành:** PDB là ngân sách cho voluntary eviction qua Eviction API; Deployment maxUnavailable và maxSurge là giới hạn riêng của Rolling Update. Muốn bảo trì an toàn, cần kết hợp PDB đúng selector, readiness chính xác, đủ replica/capacity, phân bố Pod hợp lý và lịch maintenance không xung đột với rollout. Luôn đọc disruptionsAllowed và trạng thái Pod thực tế trước khi drain.
