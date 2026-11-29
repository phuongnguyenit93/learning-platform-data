# Deployment quản lý ReplicaSet và vòng đời ứng dụng không trạng thái

> **Chương:** ReplicaSet và Deployment  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`
>
> Kubernetes điều phối Pod, Service, mạng, lưu trữ, scheduling, RBAC và autoscaling theo nguyên tắc **trạng thái mong muốn**. Đối với API, web frontend và worker có thể thay thế nhau, **Deployment** là cơ chế phổ biến để duy trì số Pod, cập nhật image/cấu hình, theo dõi rollout và khôi phục khi Pod mất. Bài học giải thích cách Deployment quản lý **ReplicaSet**, ReplicaSet quản lý **Pod**, và vì sao thiết kế **không trạng thái (stateless)** giúp các vòng điều khiển này hoạt động an toàn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt trách nhiệm của **Deployment**, **ReplicaSet**, **Pod**, **scheduler** và **kubelet**.
2. Diễn giải vòng reconcile từ `Deployment.spec` đến ReplicaSet và những Pod đang chạy, phân biệt **desired**, **current**, **updated**, **ready** và **available replicas**.
3. Viết một Deployment tự chứa với selector, Pod template, image, requests/limits, readiness/liveness, rolling update và Service riêng.
4. Giải thích vì sao sửa **`spec.template`** thường tạo ReplicaSet/revision mới, còn **scale số replica** không nhất thiết tạo một revision rollout.
5. Tính và quan sát `maxSurge`, `maxUnavailable`, `minReadySeconds`, `progressDeadlineSeconds` trong rolling update.
6. Thực hành `kubectl scale`, `set env` hoặc `set image`, `rollout status`, `history` và `undo` có kiểm soát.
7. Đối chiếu Deployment với **StatefulSet** và **Job**, chọn đúng cơ chế cho workload stateless.
8. Khắc phục lỗi rollout kẹt do readiness, image pull, scheduling, quota, cấu hình, HPA/GitOps hoặc backend Service mà không xóa bừa Pod/ReplicaSet.

## 1. Vì sao cần Deployment thay vì tạo Pod trực tiếp?

Một Pod là đơn vị chạy container trên một node, nhưng một Pod riêng lẻ **không tự đảm bảo được thay thế** nếu nó bị xóa khỏi API. Nếu bạn tạo:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-single
spec:
  containers:
    - name: web
      image: nginx:1.28-alpine
~~~

thì Kubernetes có thể chạy và restart container trong Pod theo chính sách restart, nhưng **không có controller Deployment/ReplicaSet** bảo đảm tạo Pod mới khi đối tượng `web-single` bị xóa. Một ứng dụng web thật thường cần nhiều replica và khả năng cập nhật mà không phải tự tay quản lý từng Pod.

Deployment cho phép bạn khai báo:

- **`replicas`:** mong muốn có bao nhiêu Pod tương đương.
- **`selector`:** Pod nào thuộc tập workload của Deployment.
- **`template`:** mẫu tạo từng Pod: container image, probes, labels, resources, volumes.
- **`strategy`:** quy tắc thay thế Pod khi mẫu thay đổi.

Controller sẽ liên tục **quan sát thực tế và điều chỉnh** để tiến gần trạng thái mong muốn. Nếu Pod bị xóa, ReplicaSet được Deployment quản lý sẽ cố tạo Pod mới; nếu image đổi, Deployment điều phối các ReplicaSet cũ/mới trong quá trình cập nhật.

### 1.1. Ba lớp khác nhau: Deployment → ReplicaSet → Pod

~~~mermaid
flowchart TB
    U["Người vận hành / GitOps: Deployment.spec"] --> D["Deployment controller"]
    D --> RS1["ReplicaSet cũ: image v1"]
    D --> RS2["ReplicaSet mới: image v2"]
    RS1 --> P1["Pod phiên bản v1"]
    RS2 --> P2["Pod phiên bản v2 - A"]
    RS2 --> P3["Pod phiên bản v2 - B"]
    S["Scheduler"] -. "Gán Pod tới node" .-> P1
    S -. "Gán Pod tới node" .-> P2
    S -. "Gán Pod tới node" .-> P3
    K["Kubelet / runtime trên mỗi node"] -. "Chạy container và báo trạng thái" .-> P2
~~~

Sơ đồ diễn tả các **trách nhiệm logic**, không phải một lần gọi trực tiếp từ từng mũi tên. Cụ thể:

| Thành phần | Đối tượng nó chủ yếu quản lý | Trách nhiệm cốt lõi |
| --- | --- | --- |
| **Deployment controller** | ReplicaSet thuộc Deployment | Tạo ReplicaSet theo Pod template, phân bổ replica giữa tập cũ/mới, giám sát tiến độ rollout |
| **ReplicaSet controller** | Pod thuộc ReplicaSet | Cố duy trì đúng số Pod mong muốn cho ReplicaSet, tạo Pod bù khi thiếu |
| **Scheduler** | Pod chưa được gán node | Chọn node đáp ứng tài nguyên và ràng buộc |
| **Kubelet + container runtime** | Container trong các Pod được gán node | Kéo image, khởi chạy/restart container, thực thi probes, báo trạng thái |
| **Service/EndpointSlice & dataplane** | Đường truy cập đến backend Ready | Giúp client dùng một địa chỉ logic để tới Pod, không tạo replica |

**Deployment không tự chọn node**, **ReplicaSet không tự giải quyết lỗi app**, **Service không tự tạo Pod**. Những trách nhiệm tách biệt này là cơ sở để chẩn đoán đúng khi một ứng dụng không đạt trạng thái mong muốn.

### 1.2. Vì sao thường không tạo ReplicaSet trực tiếp?

ReplicaSet đã có khả năng giữ số lượng Pod, nhưng nó **không cung cấp lớp điều phối cập nhật ứng dụng tiện dụng như Deployment**. Tạo ReplicaSet trực tiếp buộc bạn tự xử lý nhiều bước thay đổi Pod template, thay thế tập Pod cũ, revision và rollback.

Kubernetes thường khuyến nghị dùng **Deployment** để quản lý các ReplicaSet phục vụ ứng dụng stateless. ReplicaSet vẫn hiện diện trong cluster và cần biết để debug, nhưng **không nên sửa tay** `replicas` hoặc Pod template của ReplicaSet thuộc Deployment: vòng reconcile của Deployment có thể ghi đè thay đổi đó.

## 2. Trạng thái mong muốn và vòng reconcile

Giả sử bạn khai báo:

~~~yaml
spec:
  replicas: 3
~~~

Giá trị 3 là **mong muốn**, không phải lời hứa rằng ngay lập tức có ba Pod Ready. Controller làm việc bất đồng bộ qua API:

1. API server lưu Deployment mới.
2. Deployment controller nhận thấy Deployment chưa có ReplicaSet tương ứng mẫu Pod.
3. Controller tạo ReplicaSet với số replica mục tiêu.
4. ReplicaSet controller tạo Pod nếu số Pod thuộc quyền sở hữu ít hơn mong muốn.
5. Scheduler chọn node cho từng Pod; kubelet/CRI/CNI/volume driver chuẩn bị môi trường và khởi chạy container.
6. Kubelet báo Pod/Container status; readiness, điều kiện node và tài nguyên ảnh hưởng khả năng phục vụ.
7. Các controller tiếp tục reconcile khi Pod lỗi, node không sẵn sàng, scale hoặc rollout.

~~~text
Deployment.spec.replicas = 3
           |
           v
Deployment → ReplicaSet.spec.replicas = 3
                      |
                      v
              3 Pod được tạo
                      |
          +-----------+----------+
          |           |          |
       Pod A       Pod B       Pod C
       Ready       Ready       Pending
          |           |          |
          +-----------+----------+
                      |
             readyReplicas = 2
             desiredReplicas = 3
~~~

**Số Pod đang tồn tại không đồng nghĩa số Pod có thể nhận traffic.** Một Pod có thể ở `Running` nhưng readiness chưa đạt, hoặc `Pending` vì scheduler thiếu node phù hợp. Deployment/ReplicaSet sẽ tiếp tục duy trì số đối tượng Pod trong khi trạng thái phục vụ cần thời gian hội tụ.

### 2.1. Các lớp trạng thái cần phân biệt

| Trường/khái niệm | Nội dung thường phản ánh | Điều không nên suy luận |
| --- | --- | --- |
| `spec.replicas` | Số replica Deployment mong muốn | Không bảo đảm đó là số Pod Ready ngay lúc đọc |
| `status.replicas` | Số Pod replica hiện có theo status của Deployment | Không chứng minh tất cả phục vụ được |
| `status.updatedReplicas` | Pod thuộc ReplicaSet sử dụng Pod template mới nhất | Không chắc đã Ready |
| `status.readyReplicas` | Số replica có điều kiện Ready | Chưa chắc đủ thời gian `minReadySeconds` để Available |
| `status.availableReplicas` | Replica được tính là Available theo readiness và ngưỡng `minReadySeconds` | Không bảo đảm ứng dụng không có lỗi nghiệp vụ |
| `status.unavailableReplicas` | Thông tin về phần replica chưa đáp ứng khả năng sẵn sàng theo controller | Không phải số packet HTTP lỗi |
| `status.conditions[]` | Trạng thái `Available`, `Progressing` và lý do liên quan | Không tự động sửa hay rollback workload |
| `metadata.generation` | Thế hệ cấu hình Deployment mong muốn | Không phải số Pod hay revision image |
| `status.observedGeneration` | Thế hệ controller đã quan sát/xử lý | Có thể tạm thấp hơn khi controller đang hội tụ |

Ví dụ **đầu ra minh họa**:

~~~text
NAME          READY   UP-TO-DATE   AVAILABLE   AGE
catalog-web   2/3     3            2           18m
~~~

Đọc đúng: controller đang mong muốn 3 Pod, có 3 Pod theo mẫu mới, nhưng chỉ 2 replica Ready/Available theo thời điểm hiển thị. Cần xem Pod nào chưa đáp ứng điều kiện và vì sao; không kết luận Deployment controller hỏng chỉ từ một dòng này.

### 2.2. OwnerReferences và chuỗi sở hữu

ReplicaSet thường chứa `metadata.ownerReferences` trỏ về Deployment; Pod chứa `ownerReferences` trỏ về ReplicaSet. Nhờ đó controller biết tài nguyên do ai quản lý.

~~~bash
kubectl -n demo get deployments,replicasets,pods
kubectl -n demo get replicaset TEN_REPLICASET -o yaml
kubectl -n demo get pod TEN_POD -o yaml
~~~

Tìm `metadata.ownerReferences` trong kết quả. Chỉ dùng **tên/UID thực tế** đã đọc từ cluster, không đoán tên dựa trên chuỗi hash trong ví dụ.

Không nên xóa ReplicaSet cũ chỉ vì nó có `replicas: 0`: nó có thể là **lịch sử rollout** mà Deployment cần để rollback. Việc giữ bao nhiêu revision cũ do `revisionHistoryLimit` và bộ điều khiển quản lý.

## 3. "Không trạng thái" nghĩa là gì trong Deployment?

**Stateless** ở đây không có nghĩa "ứng dụng không xử lý dữ liệu". Nó nghĩa là **mỗi replica có thể được thay thế** mà không cần giữ một danh tính Pod cố định hoặc dữ liệu quan trọng chỉ tồn tại trong RAM/disk tạm của Pod đó.

Ví dụ phù hợp:

- HTTP API không lưu session chỉ trong RAM của một replica.
- Frontend SSR/web server phục vụ tài nguyên từ image, object storage hoặc dịch vụ chung.
- Worker tiêu thụ message từ queue với cơ chế ack/retry/idempotency thích hợp.
- Gateway hoặc proxy mà cấu hình có thể nạp lại trên Pod mới.

Ví dụ ít phù hợp nếu chưa thiết kế thêm:

- Database cần danh tính replica ổn định, volume theo thứ tự và quy trình nhân bản/phục hồi riêng.
- Tiến trình xử lý dữ liệu dài nhưng **không có checkpoint**, sẽ mất toàn bộ tiến độ khi Pod bị thay.
- Hệ thống giữ session duy nhất trong memory của một Pod rồi kỳ vọng phiên vẫn sống sau rollout.
- Workload yêu cầu mỗi replica có địa chỉ/volume ổn định theo ordinal.

### 3.1. Thiết kế để Pod có thể thay thế

Một ứng dụng dễ vận hành bằng Deployment thường có các đặc điểm:

1. **Trạng thái cần giữ** được chuyển sang database, object storage, cache/queue phù hợp hoặc thiết kế token/session stateless.
2. **Config** được nạp từ nguồn có quản lý như ConfigMap/Secret hoặc dịch vụ cấu hình, không sửa tay trong filesystem container đang chạy.
3. **Startup và readiness** có thể kiểm tra được; Pod mới có thể bắt đầu nhận traffic mà không lệ thuộc danh tính Pod cũ.
4. **Shutdown** xử lý SIGTERM, ngừng nhận request mới, drain kết nối trong giới hạn thời gian.
5. **Retry và idempotency** được thiết kế cho request/worker để chịu được thay Pod giữa chừng.
6. **Log và metric** đẩy tới hệ thống quan sát ngoài vòng đời Pod.
7. **Resource requests/limits** phản ánh mức sử dụng để scheduler, HPA và quản trị capacity hoạt động hợp lý.

**Vẫn có thể dùng Deployment với ứng dụng có trạng thái bên ngoài**, ví dụ API gọi PostgreSQL; điều kiện là Pod API thay thế nhau được. Nhưng **chỉ gắn PVC vào Deployment không tự biến ứng dụng thành stateless**, cũng không bảo đảm dữ liệu bền vững hoặc khả năng gắn volume đồng thời.

### 3.2. Deployment, StatefulSet và Job: chọn đúng loại

| Tiêu chí | Deployment | StatefulSet | Job |
| --- | --- | --- | --- |
| Mục đích phổ biến | Dịch vụ dài hạn, replica thay thế nhau | Workload cần danh tính Pod ổn định/volume riêng và thứ tự | Công việc hữu hạn có điều kiện hoàn thành |
| Tên Pod | Thường được tạo động, thay khi rollout | Tên có ordinal tương đối ổn định | Tên thuộc lần chạy Job, có thể thay khi retry |
| Định danh replica | Thường không cố định | Có danh tính mạng/PVC theo ordinal khi cấu hình phù hợp | Gắn với lần chạy |
| Rollout | RollingUpdate/Recreate qua ReplicaSet | Cơ chế riêng của StatefulSet | Retry/completion qua Job controller |
| Tự duy trì replica phục vụ | Có | Có | Không theo nghĩa dịch vụ chạy mãi |
| Điều không nên giả định | Pod giữ nguyên IP/RAM qua rollout | StatefulSet tự nhân bản database/backup | Job chạy exactly-once |

Đây là định hướng lựa chọn; việc triển khai đúng vẫn cần xem semantics của storage, networking, controller và ứng dụng.

## 4. Đọc một Deployment manifest từ đầu đến cuối

Dưới đây là ví dụ cho một web service **stateless**. File gồm **Deployment** và **Service** để minh họa cả vòng đời Pod lẫn điểm truy cập ổn định. Namespace `demo` được giả định **đã tồn tại** trong cluster lab.

~~~yaml
# catalog-demo.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-web
  namespace: demo
  labels:
    app: catalog-web
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 5
  progressDeadlineSeconds: 180
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-web
  template:
    metadata:
      labels:
        app: catalog-web
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: web
          image: nginx:1.28-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-web
  namespace: demo
spec:
  type: ClusterIP
  selector:
    app: catalog-web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

**Lưu ý về image:** `nginx:1.28-alpine` là một ví dụ phiên bản image phục vụ lab. Quyền truy cập registry và tình trạng tag còn khả dụng cần được xác minh trong môi trường thực. Đối với production nên pin **digest đã kiểm thử**, quét bảo mật và kiểm soát nguồn image; tag có thể thay đổi hoặc bị gỡ.

### 4.1. Ý nghĩa của các trường quan trọng

| Trường | Ý nghĩa | Khi cấu hình sai |
| --- | --- | --- |
| `apiVersion: apps/v1` | API của Deployment | Có thể bị từ chối do API version không được phục vụ |
| `spec.replicas: 3` | Muốn duy trì 3 Pod | Pod vẫn có thể Pending/NotReady nếu hạ tầng hoặc app lỗi |
| `spec.selector.matchLabels` | Định nghĩa tập Pod do Deployment nhận diện | Phải khớp labels trong Pod template; sai có thể bị từ chối |
| `spec.template.metadata.labels` | Nhãn trên Pod mới được tạo | Service/ReplicaSet có thể không chọn đúng Pod |
| `spec.template.spec.containers[]` | Mẫu container chạy ở mỗi Pod | Sửa template thường kích hoạt rollout |
| `revisionHistoryLimit: 5` | Số ReplicaSet revision cũ Deployment muốn giữ trong điều kiện cleanup bình thường | Không tạo backup image/config/Secret bên ngoài |
| `minReadySeconds: 5` | Pod cần Ready ổn định khoảng 5 giây mới được tính Available | Probe chập chờn khiến rollout khó hội tụ |
| `progressDeadlineSeconds: 180` | Thời hạn đánh giá tiến độ rollout, tính bằng giây | Hết hạn có thể báo `ProgressDeadlineExceeded`; không tự rollback |
| `maxSurge: 1` | Có thể tạm tạo tối đa 1 Pod vượt replica mong muốn trong rolling update | Cần capacity dự phòng, quota/IP phù hợp |
| `maxUnavailable: 0` | Không chủ động giảm số Available xuống dưới mức mong muốn theo chiến lược update | Rollout có thể đứng nếu Pod mới không Ready |
| `readinessProbe` | Xác nhận container sẵn sàng nhận traffic | Sai path/port có thể làm Pod NotReady dù process đang chạy |
| `livenessProbe` | Có thể khiến kubelet restart container không còn khỏe | Quá nhạy có thể gây `CrashLoopBackOff` |
| `Service.selector` | Chọn backend theo labels | Service có thể không có EndpointSlice phù hợp |

### 4.2. Selector và Pod template phải khớp

Quan hệ tối thiểu:

~~~yaml
spec:
  selector:
    matchLabels:
      app: catalog-web
  template:
    metadata:
      labels:
        app: catalog-web
~~~

Deployment controller dùng selector nhận diện Pod/ReplicaSet liên quan. Trong `apps/v1`, `spec.selector` **bắt buộc** và nói chung là **bất biến sau khi tạo Deployment**. Nếu muốn thay cấu trúc selector, cần lập kế hoạch thay đối tượng/di chuyển workload đúng cách; không cố patch mù quáng.

Nhãn trong template có thể bổ sung các key như `version`, `team`, `tier`, nhưng phải tiếp tục thỏa selector của Deployment. Service có selector riêng: trong ví dụ, nó chọn mọi Pod có `app: catalog-web`, kể cả Pod thuộc ReplicaSet cũ/mới đang Ready trong thời gian rollout.

**Tránh selector chồng lấn** giữa các controller độc lập cùng namespace; các controller có thể tranh quyền sở hữu Pod hoặc tạo hành vi bất ngờ. Đừng dùng nhãn quá rộng như `app=web` cho nhiều workload không liên quan.

### 4.3. Pod template là "bản thiết kế" cho Pod mới

`spec.template` là cấu hình Pod mà ReplicaSet dùng để tạo Pod. Nó bao gồm:

- Image, command, args và biến môi trường của container.
- Resource requests/limits, probes, ports, volume mounts.
- Volumes, ServiceAccount, node selectors, affinity, tolerations và security context.
- Labels/annotations thuộc template.

Sửa một Pod đang chạy bằng `kubectl exec` (ví dụ ghi file config trong container) **không sửa template**. Khi Pod bị thay thế, sửa đổi thủ công có thể mất. Thay đổi bền vững phải đi qua cấu hình/image/template phù hợp với quy trình triển khai của nhóm.

### 4.4. Service là đối tượng độc lập

Manifest có Service `catalog-web` riêng bởi **Deployment không tự tạo Service**. Deployment duy trì Pod; Service cung cấp địa chỉ DNS/ClusterIP để client truy cập các Pod phù hợp và đủ điều kiện.

~~~text
Client Pod
    |
    | DNS catalog-web.demo.svc.cluster.local
    v
Service catalog-web:80
    |
    +----> Pod thuộc ReplicaSet cũ:80 (nếu Ready)
    |
    +----> Pod thuộc ReplicaSet mới:80 (nếu Ready)
~~~

Trong quá trình rollout, Service có thể gửi kết nối mới đến **cả phiên bản cũ và mới**. Vì vậy hai phiên bản phải tương thích về API, dữ liệu, schema và giao thức trong giai đoạn cùng tồn tại; rolling update không mặc nhiên bảo đảm zero downtime hoặc atomic cutover.

## 5. ReplicaSet giữ số Pod bằng cách nào?

Một ReplicaSet có:

- `spec.replicas`: số Pod mong muốn trong ReplicaSet đó.
- `spec.selector`: nhận diện tập Pod thuộc ReplicaSet.
- `spec.template`: mẫu Pod mới khi cần bổ sung.
- `status`: phản ánh trạng thái replica hiện tại.

Nếu một Pod bị xóa khỏi cluster khi ReplicaSet cần 3 Pod:

~~~text
ReplicaSet muốn 3 Pod
       |
       +-- Pod A: Ready
       +-- Pod B: Ready
       +-- Pod C: bị xóa
       |
       v
ReplicaSet controller thấy thiếu → tạo Pod D
       |
       v
Scheduler + kubelet làm Pod D chạy và có thể Ready
~~~

ReplicaSet controller **tạo Pod bù**, không làm sống lại Pod C nguyên vẹn. Pod D có UID mới, IP có thể khác, `emptyDir` mới, container restartCount mới. Kết nối TCP đang đi vào Pod C không tự được chuyển sang Pod D mà giữ nguyên session.

### 5.1. Nhãn `pod-template-hash` và tên ReplicaSet

Khi Deployment tạo ReplicaSet cho một Pod template, thường có ReplicaSet mang tên như:

~~~text
catalog-web-6d89cd7bcf
~~~

Pod thuộc ReplicaSet có thể mang tên như:

~~~text
catalog-web-6d89cd7bcf-x7m9k
~~~

Hash trong tên/nhãn giúp phân biệt các phiên bản template. **Không dựa vào một chuỗi hash cố định** hoặc tự gán nhãn hash; đây là chi tiết do controller quản lý, có thể có cơ chế xử lý xung đột.

Khi rollout mới, thường có hai ReplicaSet:

~~~text
catalog-web-OLD-HASH     replicas: 3 → 2 → 1 → 0
catalog-web-NEW-HASH     replicas: 0 → 1 → 2 → 3
~~~

Đường giảm/tăng ở đây là **minh họa**; thứ tự thực phụ thuộc `maxSurge`, `maxUnavailable`, readiness, capacity và các sự kiện điều khiển.

### 5.2. Điều gì tạo ReplicaSet mới?

Thông thường **thay đổi `Deployment.spec.template`** mới tạo revision/ReplicaSet mới, chẳng hạn:

~~~bash
# Đổi image container trong Pod template:
kubectl -n demo set image deployment/catalog-web web=nginx:1.29-alpine

# Đổi một biến môi trường trong Pod template:
kubectl -n demo set env deployment/catalog-web RELEASE_CHANNEL=v2

# Yêu cầu rollout restart (thay annotation trong Pod template):
kubectl -n demo rollout restart deployment/catalog-web
~~~

Đây là **những phương án thay thế nhau**, không cần chạy liên tiếp để hoàn thành bài. Chỉ thay image sang tag/digest đã được kiểm thử và có sẵn. `rollout restart` kích hoạt rollout bằng thay đổi annotation trên Pod template; nó **không tự cập nhật code image** nếu tag/digest không đổi.

**Scale `spec.replicas`** thông thường chỉ điều chỉnh số Pod cần có, **không tạo revision mới của Pod template**. Thay `strategy` hoặc một số trường Deployment cấp trên cũng không tự đồng nghĩa cần ReplicaSet mới nếu `template` không đổi.

## 6. Scaling: duy trì số lượng replica

### 6.1. Scale thủ công

~~~bash
# Trên namespace lab đã xác minh:
kubectl -n demo get deployment catalog-web

# Đổi từ 3 lên 5 replica:
kubectl -n demo scale deployment/catalog-web --replicas=5

# Quan sát các Pod và ReplicaSet thay đổi:
kubectl -n demo get deployment catalog-web
kubectl -n demo get replicasets -l app=catalog-web
kubectl -n demo get pods -l app=catalog-web -o wide
~~~

Khi scale từ 3 lên 5, Deployment/ReplicaSet cố tạo thêm 2 Pod **cùng mẫu hiện tại**. Không có nghĩa cluster tự tạo thêm node; nếu không đủ CPU/RAM/IP hoặc bị quota/taint chặn, Pod mới có thể Pending.

### 6.2. Scale về 0

~~~bash
# Chỉ dành cho workload lab, không áp dụng bất ngờ lên dịch vụ đang có người dùng:
# kubectl -n demo scale deployment/catalog-web --replicas=0
~~~

Scale 0 yêu cầu **không còn Pod phục vụ**, nhưng đối tượng Deployment/Service vẫn tồn tại. Đây không phải cách bảo vệ dữ liệu trong RAM/`emptyDir`, và Service có thể không còn backend.

### 6.3. Nếu có HPA hoặc GitOps, ai giữ quyền điều khiển replicas?

**Horizontal Pod Autoscaler (HPA)** có thể điều chỉnh scale subresource của Deployment dựa trên metrics; **GitOps/IaC** có thể liên tục reconcile cấu hình declarative. Khi đó:

- Lệnh `kubectl scale` thủ công có thể bị HPA đưa về mức nó tính toán.
- Nếu bạn reapply manifest với `spec.replicas: 3` trong khi muốn 5, tùy cơ chế field management và workflow, giá trị có thể trở lại 3.
- GitOps có thể đưa thay đổi thủ công của image/env về giá trị khai báo trong repository.

**Không nên đồng thời quản lý cùng một field bằng nhiều nguồn sự thật mà không có quy ước.** Với HPA, nhóm thường thiết kế cách quản lý `replicas` để tránh tranh chấp; khi cần thay ngưỡng scale hãy điều chỉnh HPA/nguồn cấu hình thích hợp.

### 6.4. Nhiều replica có bảo đảm HA?

Chưa đủ. Nếu ba Pod cùng nằm trên một node, node đó lỗi có thể khiến cả ba replica gián đoạn. Nếu ba Pod đều phụ thuộc cùng một database đơn lẻ, đó vẫn là điểm lỗi chung. HA cần tính thêm:

- **Topology spread/anti-affinity** theo node/zone.
- **Node capacity, requests/limits** và khả năng autoscale.
- **Readiness, termination, connection draining**.
- **Service/backend availability** và chính sách NetworkPolicy.
- **Dịch vụ phụ thuộc**, storage và cơ chế backup/phục hồi.

Replica là điều kiện quan trọng, **không phải bảo đảm zero downtime**.

## 7. RollingUpdate: Deployment thay phiên bản như thế nào?

`RollingUpdate` là chiến lược thường dùng để giảm gián đoạn khi thay mẫu Pod: Deployment tạo dần Pod của ReplicaSet mới và giảm dần Pod ReplicaSet cũ, trong giới hạn được cấu hình.

~~~mermaid
flowchart LR
    A["Deployment v1: 3 Pod Ready"] --> B["Thay .spec.template"]
    B --> C["Tạo ReplicaSet v2"]
    C --> D["Tạo Pod v2 trong maxSurge"]
    D --> E{"Pod v2 Ready và đủ minReadySeconds?"}
    E -->|Chưa| W["Giữ Pod cũ theo giới hạn maxUnavailable; điều tra lỗi"]
    W --> E
    E -->|Rồi| F["Tăng replica mới, giảm replica cũ"]
    F --> G{"Đủ replica mới Available?"}
    G -->|Chưa| D
    G -->|Rồi| H["Rollout hoàn tất; ReplicaSet cũ có thể còn 0 Pod"]
~~~

### 7.1. `maxSurge` và `maxUnavailable`

| Trường | Vai trò | Khi đặt giá trị thấp/cao |
| --- | --- | --- |
| `maxSurge` | Số replica **vượt** mức mong muốn được phép tồn tại tạm trong rollout | Tăng surge cần CPU/RAM/IP/quota dự phòng; surge thấp có thể làm rollout chậm |
| `maxUnavailable` | Số replica được phép **không Available** trong lúc rollout | 0 ưu tiên giữ năng lực phục vụ nhưng có thể kẹt nếu Pod mới không Ready |

Có thể dùng **số nguyên** hoặc **tỷ lệ phần trăm**. Khi tính từ phần trăm:

- `maxSurge` thường được **làm tròn lên**.
- `maxUnavailable` thường được **làm tròn xuống**.
- Không thể cấu hình cả hai bằng 0.

Ví dụ `replicas: 3`, cấu hình thường gặp `maxSurge: 25%` và `maxUnavailable: 25%`:

~~~text
maxSurge = ceil(3 × 25%) = ceil(0.75) = 1
maxUnavailable = floor(3 × 25%) = floor(0.75) = 0

Số Pod tối đa trong rollout  ≈ 3 + 1 = 4
Số replica Available tối thiểu mong muốn theo strategy ≈ 3 - 0 = 3
~~~

Với manifest lab, chúng ta dùng **`maxSurge: 1`, `maxUnavailable: 0`** để thấy rõ mô hình. Điều này **không bảo đảm tuyệt đối** trạng thái thực tế luôn có ba Pod khỏe: node có thể sập, probes có thể thất bại hoặc application có lỗi. Chiến lược giới hạn **những lần giảm/tăng do controller thực hiện**, không chống lại mọi sự cố hạ tầng.

### 7.2. Diễn biến rolling update với ba replica

Giả sử ban đầu ba Pod v1 đều Available:

| Thời điểm logic | Pod v1 | Pod v2 | Tổng Pod | Ý nghĩa |
| --- | ---: | ---: | ---: | --- |
| Trước rollout | 3 | 0 | 3 | Cả ba Pod v1 đang phục vụ |
| Bắt đầu | 3 | 1 | 4 | Tạo thêm một Pod v2 theo `maxSurge: 1` |
| Pod v2 Available | 2 | 1 | 3 | Có thể giảm một Pod v1 vì vẫn duy trì ba Available |
| Tiếp tục | 2 | 2 | 4 | Tạo Pod v2 kế tiếp |
| Gần xong | 1 | 2 | 3 | Pod mới đạt điều kiện rồi giảm tiếp Pod cũ |
| Kết thúc | 0 | 3 | 3 | ReplicaSet v2 đủ ba Pod Available |

Đây là **minh họa lý tưởng**. Thực tế còn độ trễ scheduling, image pull, readiness, `minReadySeconds`, kết nối đang phục vụ, resource quota và giới hạn node.

### 7.3. `minReadySeconds` và `progressDeadlineSeconds`

`minReadySeconds` yêu cầu Pod duy trì trạng thái Ready liên tục đủ khoảng thời gian đó mới được tính là Available. Ví dụ `minReadySeconds: 5` giúp tránh tính một Pod chỉ vừa Ready thoáng qua là Available ngay.

`progressDeadlineSeconds` quy định khoảng thời gian Deployment được phép **không có tiến triển đáng kể** trước khi controller đánh dấu rollout không tiến triển theo điều kiện `Progressing=False`, reason thường là `ProgressDeadlineExceeded`. Nó **không tự động rollback**; bạn phải chẩn đoán/sửa cấu hình, thực hiện rollback theo quy trình hoặc để bộ điều khiển cấp cao hơn xử lý nếu được cấu hình riêng.

Lệnh:

~~~bash
kubectl -n demo rollout status deployment/catalog-web
~~~

có thể tiếp tục theo dõi, kết thúc thành công hoặc báo lỗi/timed out khi rollout không hội tụ. Đừng bỏ qua exit code trong CI pipeline.

### 7.4. `Recreate` khác `RollingUpdate`

Deployment còn hỗ trợ `strategy.type: Recreate`: khi thay template, controller chấm dứt các Pod phiên bản cũ trước khi tạo Pod mới theo chiến lược Recreate. Điều này có thể gây **khoảng trống phục vụ**, nhưng đôi khi được chọn khi hai phiên bản không thể cùng chạy an toàn.

| Tiêu chí | RollingUpdate | Recreate |
| --- | --- | --- |
| Pod cũ/mới cùng tồn tại | Thường **có** | Thường được tránh trong thay phiên bản |
| Khả năng hạn chế downtime | Tốt hơn khi probes/capacity/app phù hợp | Có khả năng downtime rõ rệt |
| Yêu cầu tương thích hai version | Quan trọng vì có thể cùng nhận traffic | Ít đồng thời hơn nhưng vẫn cần xử lý dữ liệu/phụ thuộc |
| Độ phức tạp | Cần chọn surge/unavailable, probes, resource dự phòng | Mô hình đơn giản hơn nhưng gián đoạn lớn hơn |

**Không hiểu Recreate là thao tác xóa/redeploy ngay lập tức không có trạng thái trung gian.** Nó vẫn là quá trình bất đồng bộ theo controller và kubelet.

## 8. Readiness, Service và quá trình rút Pod cũ khỏi lưu lượng

Deployment đảm bảo *bao nhiêu Pod mong muốn và chúng được cập nhật thế nào*. **Service** đảm bảo *client tìm và kết nối tới backend ra sao*. Hai đối tượng hoạt động độc lập nhưng bổ sung cho nhau.

### 8.1. Vì sao readiness quyết định chất lượng rollout?

Pod v2 mới có thể:

1. Được tạo và schedule thành công.
2. Kéo image và chạy container.
3. Tải cấu hình, làm nóng cache, kết nối database.
4. Đạt readiness probe.
5. Đủ thời gian `minReadySeconds` để Deployment tính Available.

Nếu readiness trả lỗi vì cấu hình, Pod có thể `Running` nhưng **không được tính Available**. Với `maxUnavailable: 0`, Deployment thường giữ Pod cũ để bảo vệ năng lực phục vụ, khiến rollout có vẻ "đứng". Đó là hành vi cần hiểu, không nhất thiết là bug của Deployment.

### 8.2. Pod đang kết thúc và kết nối đang mở

Khi Deployment giảm replica cũ:

- Pod nhận deletion timestamp và bước vào quá trình termination theo semantics Kubernetes.
- EndpointSlice và các dataplane/proxy/LB có thể cần thời gian để loại hoặc xử lý endpoint đang kết thúc.
- Kubelet thực hiện grace period, có thể chạy `preStop`, sau đó gửi tín hiệu kết thúc đến tiến trình theo cơ chế runtime.
- Ứng dụng cần ngừng nhận kết nối mới, hoàn tất request đang xử lý trong giới hạn và đóng tài nguyên thích hợp.

**Một kết nối TCP/WebSocket đang mở không tự "di chuyển" sang Pod khác** khi rollout. Hãy thiết kế client reconnect, retry có giới hạn, idempotency và graceful shutdown theo nhu cầu thực tế.

### 8.3. Đừng nhầm `READY` với kết quả nghiệp vụ

Liveness/readiness chỉ kiểm tra những gì bạn định nghĩa. Một endpoint `/healthz` trả HTTP 200 vẫn có thể không phát hiện lỗi logic thanh toán, lỗi dữ liệu stale hoặc downstream có tỷ lệ lỗi tăng. Ngoài `kubectl get`, production cần:

- **Request success/error rate**, latency và saturation.
- Số replica Ready/Available, thời gian rollout, lượng restart.
- Metric và tracing của dependency.
- Canary/blue-green hoặc chiến lược phát hành nâng cao nếu mức độ rủi ro cao.

Deployment rolling update không có khái niệm **canary weighted traffic** đầy đủ theo tỷ lệ request ở L7; cần giải pháp ingress/gateway/service mesh/rollout controller tương ứng nếu muốn kiểm soát traffic chính xác.

## 9. Revision, rollout history và rollback

Khi Pod template thay đổi, Deployment thường tạo ReplicaSet mới và revision tương ứng. Bạn có thể quan sát:

~~~bash
kubectl -n demo rollout history deployment/catalog-web
kubectl -n demo get replicasets -l app=catalog-web
kubectl -n demo describe deployment catalog-web
~~~

### 9.1. Rollback cơ bản

~~~bash
# Quay về revision phù hợp trước đó, nếu còn trong history.
kubectl -n demo rollout undo deployment/catalog-web

# Có thể chọn revision cụ thể đã được liệt kê.
# kubectl -n demo rollout undo deployment/catalog-web --to-revision=2

# Đợi và kiểm tra rollout sau rollback.
kubectl -n demo rollout status deployment/catalog-web
kubectl -n demo get deployments,replicasets,pods -l app=catalog-web
~~~

`rollout undo` thay đổi Pod template theo revision được giữ. Đây là **thao tác cập nhật Deployment**, không phải việc resurrect các Pod cũ hoặc giữ nguyên kết nối của chúng.

### 9.2. Giới hạn của rollback

Rollback Deployment **không tự động**:

- Khôi phục schema hoặc dữ liệu database đã migration.
- Khôi phục nội dung ConfigMap/Secret đã thay đổi độc lập ngoài template.
- Khôi phục môi trường cloud, external queue hay cache cũ.
- Khôi phục PVC/`emptyDir` hay Pod IP đã mất.
- Đảm bảo image cũ còn tải được nếu registry đã xóa tag/digest hoặc không có quyền truy cập.
- Phục hồi traffic/session đang mở sang Pod mới.

Nếu revision cũ đã bị xóa theo `revisionHistoryLimit` hoặc cleanup policy, `undo --to-revision` có thể không còn dữ liệu để thực hiện. **Deployment revision không phải hệ thống backup release hoàn chỉnh**.

### 9.3. Pause và resume

Đối với một số quy trình triển khai, bạn có thể tạm dừng rollout Deployment:

~~~bash
# Chỉ khi chủ động điều khiển Deployment thuộc quyền sở hữu:
kubectl -n demo rollout pause deployment/catalog-web

# Sau khi hoàn tất các thay đổi template có kiểm soát:
kubectl -n demo rollout resume deployment/catalog-web
kubectl -n demo rollout status deployment/catalog-web
~~~

Pause giúp gom nhiều thay đổi Pod template trước khi tiếp tục rollout, nhưng **không phải nút "đóng băng" mọi hoạt động của Pod/ReplicaSet**. Pod vẫn có thể lỗi, bị thay thế hoặc scale do các tác nhân khác; cần hiểu phạm vi và tác động trước khi dùng trên production.

## 10. Bài lab: quan sát Deployment quản lý ReplicaSet

Lab dùng namespace `demo` và manifest `catalog-demo.yaml` ở Mục 4. **Chỉ thực hiện trên cluster thực hành đã xác minh context và quyền**, không dùng Deployment production. Lệnh chủ yếu chỉ đọc; các thao tác tạo/scale/update/undo/xóa được đánh dấu rõ.

### 10.1. Xác minh cluster/namespace trước khi ghi

~~~bash
kubectl config get-contexts
kubectl config current-context
kubectl cluster-info
kubectl get namespaces

# Nếu có quyền và namespace demo chưa tồn tại:
# kubectl create namespace demo
~~~

**Đừng tạo namespace `demo` nếu tổ chức đã dùng nó cho workload khác.** Nếu phải dùng namespace khác, thay `metadata.namespace` trong cả hai resource của manifest và mọi lệnh `-n` cho nhất quán.

### 10.2. Áp dụng manifest và xem quan hệ sở hữu

~~~bash
# Chỉ trên namespace lab; file cần chứa Deployment + Service như phần 4.
kubectl apply -f catalog-demo.yaml

kubectl -n demo rollout status deployment/catalog-web --timeout=180s
kubectl -n demo get deployment catalog-web -o wide
kubectl -n demo get replicasets -l app=catalog-web -o wide
kubectl -n demo get pods -l app=catalog-web -o wide
kubectl -n demo get service catalog-web
kubectl -n demo get endpointslices -l kubernetes.io/service-name=catalog-web
~~~

Kỳ vọng nếu cluster đủ tài nguyên, image kéo được và readiness thành công:

~~~text
deployment/catalog-web     READY 3/3
replicaset/<hash-mới>      DESIRED 3, CURRENT 3, READY 3
pod/<hash>-...             3 Pod có Ready
service/catalog-web        ClusterIP và port 80
~~~

Tên hash/IP thực tế khác mỗi cluster. Không coi một output minh họa là bằng chứng lab đã chạy thành công nếu chưa kiểm tra thực tế.

Để thấy chuỗi owner:

~~~bash
# Lấy tên ReplicaSet và Pod từ kết quả get; không đoán tên.
kubectl -n demo get replicasets -l app=catalog-web
kubectl -n demo get pods -l app=catalog-web

kubectl -n demo get replicaset TEN_RS -o yaml
kubectl -n demo get pod TEN_POD -o yaml
~~~

Trong YAML tìm `metadata.ownerReferences`: ReplicaSet do Deployment sở hữu và Pod do ReplicaSet sở hữu.

### 10.3. Scale mà không tạo revision template mới

~~~bash
kubectl -n demo scale deployment/catalog-web --replicas=5
kubectl -n demo get deployment catalog-web -w
~~~

Nhấn Ctrl+C khi đã quan sát. Sau đó:

~~~bash
kubectl -n demo get replicasets -l app=catalog-web
kubectl -n demo get pods -l app=catalog-web -o wide
kubectl -n demo rollout history deployment/catalog-web
~~~

Quan sát: Pod mới được tạo thêm; thông thường **cùng một ReplicaSet** hiện tại tăng số replicas, không xuất hiện revision Pod template mới chỉ vì scale. Nếu Pod Pending, xem `kubectl describe pod` và node capacity trước khi tăng thêm.

Trở lại 3 replica trước bước rollout:

~~~bash
kubectl -n demo scale deployment/catalog-web --replicas=3
kubectl -n demo get deployment catalog-web
~~~

### 10.4. Tạo revision mới bằng thay đổi Pod template an toàn

Để tránh phụ thuộc vào việc registry có image mới, lab dùng thay đổi **biến môi trường không được nginx sử dụng**. Dù ứng dụng không đọc biến này, trường `spec.template.spec.containers[].env` thay đổi và vẫn kích hoạt rollout.

~~~bash
kubectl -n demo set env deployment/catalog-web RELEASE_CHANNEL=v2

# Theo dõi rollout và ReplicaSet mới.
kubectl -n demo rollout status deployment/catalog-web --timeout=180s
kubectl -n demo get replicasets -l app=catalog-web -o wide
kubectl -n demo get pods -l app=catalog-web -o wide
kubectl -n demo rollout history deployment/catalog-web
~~~

**Thay đổi này chỉ phục vụ quan sát cơ chế**, không phải phát hành phiên bản nginx mới. Trong production, revision thường hình thành từ image digest/cấu hình app/Pod template đã được pipeline kiểm thử, chứ không cần thêm biến env giả.

Nếu muốn quan sát update image thực sự sau khi xác minh image tag ở registry và tính tương thích:

~~~bash
# Tùy chọn; không chạy khi chưa xác nhận tag đã tồn tại trong registry.
# kubectl -n demo set image deployment/catalog-web web=nginx:1.29-alpine
~~~

### 10.5. Quan sát khác biệt giữa ReplicaSet cũ và mới

~~~bash
kubectl -n demo get replicasets -l app=catalog-web
kubectl -n demo describe deployment catalog-web
kubectl -n demo rollout history deployment/catalog-web
~~~

Bạn thường thấy ReplicaSet cũ có `DESIRED: 0` và ReplicaSet mới có `DESIRED: 3` sau rollout thành công. ReplicaSet cũ được giữ theo history/revision policy để hỗ trợ rollback.

Nếu tạo thêm một revision, `revisionHistoryLimit` không đảm bảo tất cả ReplicaSet cũ luôn tồn tại ở mọi thời điểm; controller cleanup khi thỏa điều kiện của nó.

### 10.6. Rollback và kiểm tra hiệu lực

~~~bash
kubectl -n demo rollout undo deployment/catalog-web
kubectl -n demo rollout status deployment/catalog-web --timeout=180s
kubectl -n demo get deployment catalog-web -o yaml
kubectl -n demo get replicasets -l app=catalog-web
kubectl -n demo rollout history deployment/catalog-web
~~~

Tìm `RELEASE_CHANNEL` trong Pod template để đối chiếu với revision trước/sau. Rollback không nhất thiết giảm số thứ tự revision; nó thường là một hành động thay đổi trạng thái triển khai trên cơ sở lịch sử có sẵn.

### 10.7. Quan sát Pod bị mất và ReplicaSet tạo bù

Chỉ trên **Deployment lab đã xác minh**:

~~~bash
kubectl -n demo get pods -l app=catalog-web -o wide

# Chọn tên Pod thật từ kết quả trên.
# kubectl -n demo delete pod TEN_POD_LAB

# Quan sát Pod thay thế và UID mới.
kubectl -n demo get pods -l app=catalog-web -w
~~~

Nếu Pod bị xóa, ReplicaSet phải cố duy trì số replica mong muốn và tạo Pod thay thế. Không chọn Pod production hoặc xóa hàng loạt. Với ứng dụng stateless và Service đúng, client thường có thể tiếp tục dùng Service DNS thay vì ghi cứng Pod IP.

### 10.8. Thực hành xử lý rollout bị kẹt — tùy chọn

Đây là bài tập gây lỗi **có chủ đích**. Chỉ thực hiện khi có quyền và **cluster lab còn đủ năng lực**, không làm trên namespace chia sẻ:

~~~bash
# Tùy chọn: sử dụng tag không tồn tại để kích hoạt ImagePullBackOff.
# kubectl -n demo set image deployment/catalog-web web=nginx:tag-khong-ton-tai-trong-lab

# Chỉ quan sát:
# kubectl -n demo get pods -l app=catalog-web
# kubectl -n demo describe pod TEN_POD_MOI
# kubectl -n demo describe deployment catalog-web
# kubectl -n demo rollout status deployment/catalog-web --timeout=60s

# Khôi phục template từ revision trước khi tiếp tục:
# kubectl -n demo rollout undo deployment/catalog-web
# kubectl -n demo rollout status deployment/catalog-web --timeout=180s
~~~

Với `maxUnavailable: 0` và `maxSurge: 1`, nếu image mới không pull được, các replica cũ khỏe thường có thể tiếp tục phục vụ trong khi rollout bị kẹt. Tuy nhiên **không coi điều đó là bảo đảm tuyệt đối** trước sự cố độc lập của node/ứng dụng.

Nếu lỗi image pull xảy ra, `rollout undo` chỉ khôi phục Pod template khi revision trước còn tồn tại; nó không sửa hạ tầng registry hoặc mọi lỗi trong Secret/ConfigMap bên ngoài template. Ghi nhận Events và lý do lỗi trước khi rollback để phục vụ phân tích.

### 10.9. Dọn tài nguyên lab

~~~bash
# Chỉ xóa Deployment và Service có trong manifest lab.
kubectl -n demo delete -f catalog-demo.yaml
~~~

Chỉ xóa namespace `demo` nếu chính bạn đã tạo riêng cho bài lab, đã kiểm kê và chắc chắn không còn tài nguyên của người khác. Lệnh xóa Deployment có thể kích hoạt xóa ReplicaSet/Pod theo chính sách propagation và thời gian xử lý bất đồng bộ; chờ xác nhận các đối tượng của lab đã biến mất.

## 11. Troubleshooting: khi Deployment không hội tụ

### 11.1. Một chuỗi kiểm tra thay vì restart bừa

~~~mermaid
flowchart TD
    A["Deployment chưa đủ Ready/Available"] --> B["kubectl get / describe deployment"]
    B --> C{"ReplicaSet mới đã tạo Pod?"}
    C -->|Không| D["Selector/template, quota, admission, controller, Events"]
    C -->|Có| E{"Pod đã được gán node?"}
    E -->|Không| F["FailedScheduling, requests, taints, affinity, quota"]
    E -->|Có| G{"Container đã khởi động?"}
    G -->|Không| H["ImagePull, Secret, volume/CSI, CNI, runtime"]
    G -->|Có| I{"Pod Ready và đủ minReadySeconds?"}
    I -->|Không| J["Probes, crash/OOM, app logs, dependency"]
    I -->|Có| K["Kiểm tra Service/EndpointSlice và traffic thực"]
~~~

### 11.2. Bộ lệnh quan sát cơ bản

~~~bash
# Xác minh đúng context, namespace và Deployment.
kubectl config current-context
kubectl -n demo get deployment catalog-web -o yaml
kubectl -n demo describe deployment catalog-web

# Thấy ReplicaSet phiên bản cũ/mới và số replica của chúng.
kubectl -n demo get replicasets -l app=catalog-web -o wide

# Xem tất cả Pod ứng dụng, node và trạng thái.
kubectl -n demo get pods -l app=catalog-web -o wide

# Với Pod lỗi, dùng tên thật từ kết quả trên.
kubectl -n demo describe pod TEN_POD_LOI
kubectl -n demo logs TEN_POD_LOI -c web --tail=100
kubectl -n demo logs TEN_POD_LOI -c web --previous --tail=100

# Xem Events và Service endpoints:
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
kubectl -n demo get svc catalog-web -o yaml
kubectl -n demo get endpointslices -l kubernetes.io/service-name=catalog-web -o yaml
~~~

`logs --previous` có thể không có nếu container chưa từng restart hoặc log đã được dọn. Đừng coi việc không có previous log là bằng chứng app khỏe; xem `containerStatuses`, Events và vòng đời Pod.

### 11.3. Triệu chứng và lớp nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Nên kiểm tra |
| --- | --- | --- |
| Deployment `0/3 Ready`, Pod `Pending` | Thiếu tài nguyên, taints, nodeSelector, quota | `describe pod` / `FailedScheduling`, node allocatable |
| Pod mới `ImagePullBackOff` | Tag sai, registry lỗi, credentials thiếu | Image thực tế, `imagePullSecrets`, Events |
| Pod mới `CrashLoopBackOff` | Entrypoint/app config, dependency, OOM, liveness | `logs --previous`, exit code, probes, resource metrics |
| Pod `Running` nhưng `0/1 Ready` | Readiness sai path/port, app chưa phục vụ | `describe pod`, probe Events, app logs |
| Pod mới Ready nhưng chưa Available | `minReadySeconds` chưa đủ, readiness chập chờn | `get deployment -o yaml`, Pod conditions |
| Có ReplicaSet mới nhưng không tăng Pod | Quota/admission, resource conflict hoặc controller issue | Deployment/ReplicaSet Events, namespace quota |
| Rollout bị `ProgressDeadlineExceeded` | Không có tiến triển đủ lâu | Image/probes/scheduling/config, status; **không tự rollback** |
| `maxSurge: 1` nhưng Pod mới Pending | Không đủ CPU/RAM/IP/quota cho Pod vượt mức | Capacity/node autoscaling/requests |
| `rollout undo` không tìm thấy revision | History đã bị cleanup, Deployment không còn bản cũ | `rollout history`, release artifact/manifest bên ngoài |
| Scale thủ công bị hoàn tác | HPA, GitOps, IaC hoặc automation khác | `get hpa`, field management, controller logs/automation |
| Deployment đủ 3 Ready nhưng client không truy cập được | Service selector/ports, DNS, NetworkPolicy, backend app | Service + EndpointSlice + Pod IP vs ClusterIP |
| Pod ở một node duy nhất dù 3 replicas | Chưa có spread/anti-affinity, node availability | `get pods -o wide`, scheduling constraints |
| Sau rollout mất session/giỏ hàng | Session chỉ ở RAM/`emptyDir` của Pod cũ | Externalize state, application/session design |
| Sau rollout phát sinh 5xx dù Pods Ready | Khác biệt version, schema, drain, downstream, readiness chưa phản ánh nghiệp vụ | API compatibility, traces/error rate, graceful shutdown |

### 11.4. Các tình huống gây hiểu nhầm

**Deployment hiện đủ replicas nhưng chưa Available.** Đó có thể là liveness/readiness khác nhau, `minReadySeconds` hoặc ứng dụng chưa khởi động. **Không tăng replica liên tục** khi nguyên nhân là image sai hoặc dependency không sẵn sàng.

**ReplicaSet cũ còn tồn tại với 0 Pod.** Đây có thể là lịch sử rollout bình thường. Không xóa bằng tay chỉ để danh sách ngắn lại nếu bạn chưa hiểu `revisionHistoryLimit`.

**Pod mới có IP khác.** Đây là đặc tính của vòng đời Pod; Service cho truy cập ổn định về mặt logic. Nếu client dùng hard-coded Pod IP, vấn đề nằm ở thiết kế client/discovery.

**Pod mới Ready nhưng request vẫn lỗi.** Readiness probe chỉ kiểm tra endpoint được khai báo; cần quan sát metric nghiệp vụ, trace, kết nối downstream, chuyển tiếp traffic và phiên bản schema.

**`rollout status` báo timed out.** Đó không nhất thiết là một lỗi Kubernetes API; quá trình còn có thể chạy sau khi client timeout. Cần đọc Deployment conditions, RS/Pod/Events để kết luận.

**Xóa Pod để "sửa" lỗi** chỉ làm ReplicaSet tạo Pod mới với **cùng template lỗi**, nếu nguyên nhân nằm trong image/config. Đây thường là cách mất thời gian và xóa đi bằng chứng trước khi root cause được tìm ra.

## 12. Thiết kế rollout an toàn cho ứng dụng stateless

### 12.1. Tương thích trong lúc hai phiên bản cùng tồn tại

RollingUpdate có thể cho v1 và v2 cùng nhận lưu lượng từ Service. Cần:

- **API backward/forward compatibility** trong giai đoạn chuyển phiên bản.
- Migration database theo hướng **expand → migrate → contract**, tránh bỏ cột ngay khi v1 còn dùng.
- Session hoặc request state không chỉ nằm trong RAM một Pod.
- Feature flags/config có quy trình chuyển đổi rõ ràng.
- Client retry có giới hạn và idempotency cho thao tác có tác dụng phụ.

Nếu hai phiên bản tuyệt đối không thể cùng chạy, cân nhắc `Recreate` hoặc cơ chế phát hành có kiểm soát khác, chấp nhận và truyền thông tác động downtime phù hợp.

### 12.2. Capacity phải tính cả Pod surge

Với `replicas: 10`, `maxSurge: 25%` có thể tạo tạm tối đa thêm 3 Pod (làm tròn lên). Nếu mỗi Pod request 500m CPU và 512Mi RAM, cần dự trù thêm khoảng **1.5 CPU và 1.5Gi RAM** cho surge ở mức yêu cầu container cơ bản, chưa tính Pod overhead, DaemonSet/node overhead hoặc các ràng buộc khác. Thiếu capacity làm rollout có thể kẹt khi giữ `maxUnavailable: 0`.

Tỷ lệ `maxUnavailable` lớn có thể giúp rollout tiến nhanh hơn trong điều kiện hạn chế capacity, nhưng tăng nguy cơ giảm năng lực phục vụ. Chọn thông số dựa trên SLO, tải thực, khả năng scale cluster và thời gian warm-up.

### 12.3. Spread và chống lỗi theo node/zone

Deployment không tự cam kết phân tán mỗi replica trên node hoặc zone riêng. Có thể thêm:

- `topologySpreadConstraints` để điều khiển phân bố theo node/zone.
- `podAntiAffinity` hoặc các nhãn/ràng buộc khác.
- Node autoscaling và capacity đủ ở nhiều failure domain.

Đừng đặt ràng buộc quá cứng khi cluster lab chỉ có một node; Pod mới có thể không schedule được. Cần thiết kế theo topology thực tế.

### 12.4. PodDisruptionBudget không thay thế chiến lược Deployment

**PodDisruptionBudget (PDB)** là công cụ giới hạn một số **voluntary disruptions** thông qua Eviction API (ví dụ drain node). PDB **không phải** công cụ điều khiển trực tiếp số Pod mà Deployment có thể thay trong rolling update; Deployment dùng `maxSurge`/`maxUnavailable` và chính sách riêng. Không cấu hình PDB rồi mặc định mọi rollout đều được giữ đủ replica.

### 12.5. RBAC, GitOps và trường cấu hình

Người vận hành cần quyền API phù hợp để đọc/patch/update Deployment, ReplicaSet, Pod hoặc các đối tượng liên quan. RBAC giúp giới hạn **ai được đổi trạng thái mong muốn**; nó không đảm bảo rollout khỏe hoặc chặn network traffic nội bộ. Khi dùng GitOps/IaC, cần thay manifest trong **nguồn sự thật** thay vì chỉ `kubectl set image` thủ công rồi bị automation hoàn tác.

### 12.6. Giám sát sau khi rollout hoàn tất

`kubectl rollout status` thành công là một **tín hiệu kỹ thuật**, không phải bằng chứng toàn bộ nghiệp vụ đúng. Theo dõi:

| Chỉ số | Vì sao có ích |
| --- | --- |
| Ready/Available replicas | Biết số replica phục vụ theo điều kiện Kubernetes |
| Request 5xx/timeout và latency | Phát hiện lỗi nghiệp vụ hoặc sự cố mạng qua Service |
| Container restarts/OOM | Phát hiện crash và thiếu tài nguyên |
| CPU/memory/queue backlog | Xác nhận workload không quá tải |
| Rollout duration và conditions | Phát hiện tiến trình kẹt hoặc deadline vượt |
| Dependency health | Phân biệt lỗi image mới với DB/queue/registry/CNI/CSI |
| Pod placement theo node/zone | Đánh giá khả năng chịu lỗi |

Đặc biệt, tính đúng đắn của rollout phải được đo bằng **traffic thực và hành vi ứng dụng**, không chỉ bằng số Pod Running.

## 13. Case study: một API 4 replica được cập nhật khi cao điểm

Giả sử hệ thống `orders-api` có bốn Pod Ready phía sau một Service. Mỗi Pod request 250m CPU và 256Mi RAM. Team chuẩn bị deploy v2, đồng thời phải xử lý hàng trăm request/giây.

### 13.1. Kế hoạch cập nhật

Nhóm chọn:

~~~yaml
replicas: 4
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
minReadySeconds: 10
progressDeadlineSeconds: 300
~~~

**Hệ quả:** Deployment có thể tạm tạo Pod thứ năm, giữ bốn replica Available trong quá trình controller chủ động thay đổi khi các điều kiện cho phép, và chỉ tính Pod mới Available sau khi Ready liên tục 10 giây. Cluster cần capacity dự phòng cho Pod surge; nếu node quá tải, Pod v2 có thể Pending.

### 13.2. Vấn đề thực tế phát sinh

Pod v2 lên trạng thái `Running` nhưng readiness liên tục thất bại do API v2 dùng một field database chưa migration. Theo cấu hình:

1. ReplicaSet v2 đã tạo Pod mới.
2. Pod v2 chưa Ready/Available.
3. Deployment giữ nhiều Pod v1 để tránh giảm năng lực phục vụ theo `maxUnavailable: 0`.
4. Sau khi không có tiến triển trong ngưỡng cấu hình, `ProgressDeadlineExceeded` có thể xuất hiện.
5. `rollout status` báo lỗi nhưng không tự sửa migration hoặc rollback.

### 13.3. Cách phản ứng hợp lý

Không xóa các Pod v1 đang phục vụ. Trước hết, đọc:

~~~bash
kubectl -n demo get deployment orders-api
kubectl -n demo describe deployment orders-api
kubectl -n demo get replicasets -l app=orders-api
kubectl -n demo get pods -l app=orders-api -o wide
kubectl -n demo describe pod TEN_POD_V2
kubectl -n demo logs TEN_POD_V2 -c api --tail=100
~~~

Sau đó:

- Xác nhận lỗi thực là **khác biệt schema**, không phải thiếu node hoặc sai image.
- Quyết định sửa migration theo hướng tương thích hay rollback template nếu release không thể tiếp tục.
- Nếu rollback, hiểu rằng **migrations đã chạy** có thể không tự được đảo ngược.
- Kiểm tra tỷ lệ 5xx, latency, số replica Ready và truy cập Service sau phục hồi.

**Bài học:** Deployment cung cấp cơ chế thay Pod có kiểm soát, nhưng trách nhiệm tương thích dữ liệu và chất lượng nghiệp vụ vẫn thuộc ứng dụng/quy trình phát hành.

## 14. Bài tập và câu hỏi tự kiểm tra

### Bài tập 1 — Vẽ lại chuỗi sở hữu

Deployment `billing-api` có `replicas: 3`. Một Pod bị xóa, nhưng hai Pod còn lại vẫn Ready. Thành phần nào tạo Pod thay thế, ai chọn node và ai chạy container?

**Gợi ý đáp án:** Deployment quản lý ReplicaSet; **ReplicaSet controller** phát hiện thiếu Pod và tạo Pod mới; **scheduler** gán node; **kubelet/runtime** trên node chạy container. Pod mới không giữ UID/`emptyDir` của Pod cũ.

### Bài tập 2 — Scale có tạo ReplicaSet mới không?

Bạn đổi `spec.replicas` của Deployment từ 3 lên 6 mà không thay Pod template. Có chắc sẽ tạo ReplicaSet mới không?

**Gợi ý đáp án:** **Không**. Scale điều chỉnh số Pod của ReplicaSet hiện hành, thường không tạo rollout revision/template mới. Đối chiếu `kubectl get rs` và `rollout history`.

### Bài tập 3 — Selector và template

Deployment có:

~~~yaml
selector:
  matchLabels:
    app: checkout
template:
  metadata:
    labels:
      app: payments
~~~

Điều gì sai và sửa thế nào?

**Gợi ý đáp án:** Selector không khớp nhãn Pod template; API có thể từ chối manifest. Phải thiết kế labels phù hợp từ đầu; với Deployment `apps/v1` đã tồn tại, không tùy tiện sửa `spec.selector` vì trường này về cơ bản bất biến.

### Bài tập 4 — Tính surge/unavailable

Deployment có `replicas: 7`, `maxSurge: 25%`, `maxUnavailable: 25%`. Giới hạn theo phép làm tròn là bao nhiêu?

**Gợi ý đáp án:** `maxSurge = ceil(7×0.25) = 2`; `maxUnavailable = floor(7×0.25) = 1`. Controller có thể tạm cho tổng số Pod đến khoảng **9**, còn số Available mong muốn tối thiểu theo strategy là **6**, trước các sự cố độc lập.

### Bài tập 5 — Running nhưng chưa Available

Pod mới đã `Running` và `Ready=True` trong 2 giây, Deployment có `minReadySeconds: 10`. Có nên coi Pod đó Available ngay chưa?

**Gợi ý đáp án:** **Chưa**. Pod cần Ready ổn định đủ thời gian được cấu hình mới được tính Available theo Deployment.

### Bài tập 6 — ProgressDeadlineExceeded có tự rollback?

Sau khi image v2 bị `ImagePullBackOff`, Deployment có condition `Progressing=False`, reason `ProgressDeadlineExceeded`. Có nên chờ Kubernetes tự quay về v1?

**Gợi ý đáp án:** **Không**. Deployment báo rollout không tiến triển, nhưng không tự rollback. Cần kiểm tra image, registry, Secret, Events; thực hiện rollback hoặc sửa template theo quy trình được phê duyệt.

### Bài tập 7 — Service không nhìn thấy Pod mới

Deployment đã có ba Pod v2, nhưng Service `catalog` không có endpoint Ready. Bạn kiểm tra gì?

**Gợi ý đáp án:** Đối chiếu `Service.spec.selector` với labels của Pod, readiness/ports, EndpointSlice, app thật sự lắng nghe và NetworkPolicy. Deployment có đủ Pod không đồng nghĩa Service có backend phục vụ.

### Bài tập 8 — Giữ session trong RAM

Một web API ghi giỏ hàng vào biến global trong Pod. Rollout khiến người dùng mất giỏ hàng dù Deployment giữ đủ Available. Đây có phải lỗi ReplicaSet không?

**Gợi ý đáp án:** Không nhất thiết. Pod thay thế làm mất RAM cũ. Cần externalize session/state hoặc dùng thiết kế dữ liệu phù hợp; rolling update không giữ nguyên bộ nhớ Pod.

### Bài tập 9 — HPA và scale thủ công

Bạn chạy `kubectl scale deployment/api --replicas=10`, nhưng ít phút sau số replica là 4. Cần xem gì?

**Gợi ý đáp án:** Kiểm tra HPA, GitOps/IaC, automation khác và `spec.replicas`/managed fields. Có thể nguồn điều khiển khác đã reconcile về giá trị nó mong muốn; không liên tục scale tay khi chưa xác định owner.

### Bài tập 10 — Cũ và mới cùng nhận traffic

RollingUpdate có một Pod v1 và hai Pod v2 Ready. Service chọn tất cả Pod có `app=api`. Request có thể đi đến v1 không?

**Gợi ý đáp án:** **Có**, khi v1 còn trong tập backend đủ điều kiện. Phải thiết kế tương thích API/schema giữa hai phiên bản hoặc dùng chiến lược routing phù hợp, không giả định tất cả traffic chuyển ngay sang v2.

### Bài tập 11 — ReplicaSet cũ có `replicas: 0`

Bạn thấy ba ReplicaSet của cùng Deployment, chỉ ReplicaSet mới có Pod. Có nên xóa tất cả ReplicaSet cũ để tiết kiệm CPU?

**Gợi ý đáp án:** Không nên xóa bằng tay chỉ vì chúng tồn tại. ReplicaSet với 0 Pod không tiêu thụ CPU chạy Pod, và có thể là history hữu ích cho rollback; để Deployment xử lý theo `revisionHistoryLimit`.

### Bài tập 12 — PodDisruptionBudget có kiểm soát RollingUpdate?

Nhóm đặt PDB `minAvailable: 3` cho workload 4 replica rồi kỳ vọng PDB giới hạn số Pod Deployment được thay trong rollout. Đúng không?

**Gợi ý đáp án:** **Không đầy đủ**. PDB chủ yếu áp dụng cho voluntary disruptions qua Eviction API như drain node; Deployment rolling update dùng `maxSurge`/`maxUnavailable` và cơ chế riêng. Cần cấu hình các lớp độc lập cho mục tiêu chịu lỗi.

## 15. Checklist vận hành Deployment stateless

Trước triển khai:

- [ ] Xác minh **context, namespace, quyền RBAC** và nguồn quản lý manifest.
- [ ] Đảm bảo **selector khớp labels Pod template** và không chồng lấn với controller khác.
- [ ] Khai báo image đáng tin, phù hợp kiến trúc; production nên dùng digest đã kiểm thử.
- [ ] Có **resource requests/limits** được đánh giá theo tải, không tùy ý đặt quá thấp.
- [ ] Readiness, liveness và startup (nếu cần) đúng endpoint, thời gian warm-up và hành vi ứng dụng.
- [ ] Tách state cần giữ ra khỏi RAM/`emptyDir` của từng Pod; có backup và migration phù hợp.
- [ ] Chọn `maxSurge`, `maxUnavailable`, `minReadySeconds` và capacity đủ cho rollout.
- [ ] Kiểm tra độ tương thích v1/v2 trong giai đoạn cùng nhận traffic và xử lý graceful shutdown.
- [ ] Xem Service selector/port, EndpointSlice, DNS và chính sách network.

Trong và sau rollout:

- [ ] Theo dõi `kubectl rollout status` và exit code; xem `rollout history` khi cần.
- [ ] Đọc Deployment conditions và ReplicaSet/Pod đang dùng Pod template nào.
- [ ] Xác minh Pod Ready/Available, image thực, Events, restartCount, error rate và latency.
- [ ] Nếu kẹt, điều tra từ **Deployment → ReplicaSet → Pod → scheduler/kubelet/app** theo bằng chứng.
- [ ] Biết rõ revision có thể rollback và **giới hạn rollback đối với database/config ngoài template**.
- [ ] Không sửa tay ReplicaSet do Deployment quản lý hoặc xóa Pod hàng loạt để che triệu chứng.
- [ ] Nếu có HPA/GitOps/IaC, thay đổi tại **nguồn sự thật** tránh tranh chấp field.

## 16. Tổng kết

**Deployment không trực tiếp chạy container.** Deployment controller quản lý ReplicaSet; ReplicaSet controller duy trì Pod; scheduler chọn node; kubelet và container runtime chạy container. Chuỗi này liên tục cố đưa **trạng thái thực tế** gần **`spec` mong muốn**.

Sự khác biệt quan trọng nhất:

| Khái niệm | Ghi nhớ |
| --- | --- |
| **Deployment** | Quản lý **vòng đời phiên bản, số replica và rollout** của một workload phù hợp |
| **ReplicaSet** | Duy trì **số Pod** thuộc một mẫu/selector cụ thể |
| **Pod** | Đơn vị được lên lịch chạy container trên node; có UID/IP/vòng đời riêng |
| **RollingUpdate** | Thay dần replica cũ/mới theo `maxSurge`/`maxUnavailable` và readiness |
| **Scaling** | Đổi số Pod cần có; **không nhất thiết tạo revision mới** |
| **Rollback** | Trả lại Pod template của revision còn giữ, **không tự đảo ngược dữ liệu ngoài Deployment** |
| **Stateless** | Replica có thể bị thay mà không mất trạng thái nghiệp vụ cần giữ |

Khi viết Deployment đúng, các Pod có thể được scale và thay thế, Service vẫn cho client một điểm truy cập logic và ứng dụng có cơ chế phục hồi phù hợp. Khi rollout lỗi, hãy nhìn **Deployment conditions, ReplicaSet, Pod readiness, Events, logs và tài nguyên node** để xác định vấn đề thay vì chỉ tăng replica hoặc xóa Pod. Đây là nền tảng để mở rộng sang Service networking, storage, scheduling, RBAC, autoscaling, cập nhật an toàn và xử lý sự cố Kubernetes trên cluster thực tế.
