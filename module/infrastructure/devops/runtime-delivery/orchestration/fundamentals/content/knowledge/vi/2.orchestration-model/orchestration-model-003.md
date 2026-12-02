# Phân biệt lập lịch, thực thi và kiểm soát vòng đời workload

Trong một cluster Kubernetes, việc chạy một workload là kết quả phối hợp của nhiều thành phần. Có thành phần quyết định Pod sẽ chạy trên node nào, thành phần chuẩn bị và khởi chạy container trên node đó, và thành phần liên tục đối chiếu trạng thái thực tế với trạng thái mong muốn. Ba nhóm công việc này liên quan chặt chẽ nhưng có trách nhiệm khác nhau: **lập lịch (scheduling)**, **thực thi (execution)** và **kiểm soát vòng đời (lifecycle control)**.

Phân biệt được ba nhóm công việc giúp người vận hành hiểu vì sao một Pod có thể đã được gán node nhưng chưa chạy, vì sao container chạy nhưng ứng dụng chưa sẵn sàng nhận lưu lượng, hoặc vì sao một Pod bị xóa lại được tạo mới. Đây là nền tảng để triển khai rollout, tự phục hồi, autoscaling và chẩn đoán sự cố trong mô hình điều phối container.

## Workload, Pod và node

Trong Kubernetes, người dùng thường khai báo một đối tượng workload thay vì tự tạo và quản lý từng container. Các đối tượng phổ biến gồm:

| Đối tượng | Mục đích |
| --- | --- |
| `Deployment` | Quản lý ứng dụng không lưu trạng thái, số lượng bản sao và cập nhật phiên bản |
| `StatefulSet` | Quản lý các Pod cần định danh ổn định hoặc gắn với lưu trữ ổn định |
| `DaemonSet` | Đảm bảo một Pod được chạy trên các node phù hợp |
| `Job` | Chạy một công việc hữu hạn cho đến khi hoàn tất |
| `CronJob` | Tạo Job theo lịch |

Các workload controller tạo và quản lý Pod theo khai báo. **Pod là đơn vị nhỏ nhất được Kubernetes lập lịch**. Một Pod có thể chứa một hoặc nhiều container phối hợp chặt chẽ; các container trong cùng Pod chia sẻ network namespace và có thể dùng chung volume. Vì vậy, các container trong một Pod luôn được đặt trên cùng một node.

**Node** là máy vật lý hoặc máy ảo tham gia cluster. Mỗi node có kubelet và container runtime để nhận, chuẩn bị và chạy Pod được giao. Một cluster thường có các thành phần control plane điều phối trạng thái chung và các node cung cấp tài nguyên thực thi.

## Ba trách nhiệm trong một quy trình điều phối

| Trách nhiệm | Câu hỏi chính | Thành phần tiêu biểu | Kết quả trực tiếp |
| --- | --- | --- | --- |
| Lập lịch | Pod sẽ chạy ở node nào? | `kube-scheduler` | Pod được gán vào một node |
| Thực thi | Làm thế nào để chạy Pod trên node đã chọn? | `kubelet`, container runtime, plugin mạng và lưu trữ | Container được tạo, khởi chạy và theo dõi |
| Kiểm soát vòng đời | Cluster cần tạo, giữ, thay thế hoặc kết thúc workload như thế nào? | Các controller như Deployment, ReplicaSet, StatefulSet, Job | Trạng thái thực tế được đưa về gần trạng thái mong muốn |

Lập lịch không khởi chạy tiến trình ứng dụng. Thực thi không quyết định lại vị trí của Pod trong cluster. Controller quản lý trạng thái mong muốn và phản ứng với thay đổi, nhưng không trực tiếp chạy mã ứng dụng bên trong container.

## Quy trình từ khai báo đến khi workload chạy

Giả sử người vận hành tạo một Deployment có ba bản sao. Quy trình tổng quát diễn ra như sau:

1. Người dùng gửi manifest qua `kubectl` đến Kubernetes API server. API server xác thực yêu cầu và lưu đối tượng mong muốn vào kho trạng thái của cluster.
2. Deployment controller quan sát Deployment mới, tạo hoặc cập nhật ReplicaSet. ReplicaSet tạo các Pod để đạt số lượng bản sao được khai báo.
3. Các Pod mới chưa có node được đưa vào hàng đợi lập lịch. Scheduler chọn node phù hợp cho từng Pod và ghi kết quả gán node qua API server.
4. Kubelet trên node được chọn phát hiện Pod được giao cho node của mình. Kubelet phối hợp chuẩn bị volume, tải image khi cần và yêu cầu container runtime tạo, khởi chạy container.
5. Kubelet theo dõi container, kiểm tra probe và cập nhật trạng thái Pod lên API server. Các controller tiếp tục quan sát trạng thái để điều chỉnh workload nếu có sai lệch.

```mermaid
sequenceDiagram
    participant U as Người vận hành
    participant A as API server
    participant C as Workload controller
    participant S as Scheduler
    participant K as Kubelet trên node
    participant R as Container runtime
    U->>A: Tạo Deployment
    A->>C: Thông báo trạng thái mới
    C->>A: Tạo ReplicaSet và Pod
    A->>S: Pod chưa được gán node
    S->>A: Gán Pod vào node phù hợp
    A->>K: Pod được giao cho node
    K->>R: Tạo và khởi chạy container
    R-->>K: Trạng thái container
    K->>A: Cập nhật trạng thái Pod
    A-->>C: Trạng thái thực tế thay đổi
    C->>A: Điều chỉnh để đạt trạng thái mong muốn
```

Sơ đồ thể hiện luồng trách nhiệm chính. Trong cluster thật, các thành phần hoạt động bất đồng bộ và liên tục theo dõi API; chúng không nhất thiết thực hiện đúng một chuỗi đồng bộ duy nhất như một chương trình tuần tự.

## 1. Lập lịch: chọn node cho Pod

`kube-scheduler` theo dõi các Pod chưa được gán node. Với mỗi Pod, scheduler tìm các node thỏa mãn điều kiện rồi chọn node phù hợp nhất theo chính sách lập lịch.

Quy trình thường được mô tả qua hai nhóm bước:

- **Filter:** loại các node không đáp ứng điều kiện bắt buộc. Ví dụ, node không còn đủ CPU hoặc bộ nhớ theo resource request, không thỏa `nodeSelector` hoặc node affinity, bị taint mà Pod không có toleration tương ứng, hoặc không đáp ứng ràng buộc volume.
- **Score:** chấm điểm các node còn lại theo những tiêu chí như mức độ cân bằng tài nguyên, affinity và topology. Scheduler chọn node có điểm phù hợp nhất trong số ứng viên.

Sau khi chọn, scheduler thực hiện thao tác bind để ghi nhận node đích cho Pod. Việc này hoàn tất **quyết định vị trí**; kubelet mới là thành phần thực hiện Pod tại node đó.

### Những dữ liệu ảnh hưởng đến quyết định lập lịch

| Khai báo hoặc điều kiện | Ảnh hưởng đến lập lịch |
| --- | --- |
| `resources.requests.cpu` và `resources.requests.memory` | Cho scheduler biết lượng tài nguyên cần dành chỗ trên node |
| `nodeSelector`, node affinity | Giới hạn hoặc ưu tiên nhóm node theo nhãn |
| Taints và tolerations | Ngăn Pod vào node có taint nếu Pod không có toleration phù hợp |
| Pod affinity và anti-affinity | Đặt Pod gần hoặc tránh các Pod khác theo nhãn và topology |
| Topology spread constraints | Phân bố Pod qua các vùng hoặc node theo quy tắc cân bằng |
| Ràng buộc PersistentVolume | Có thể giới hạn node hoặc vùng mà Pod có thể sử dụng volume |

Scheduler chủ yếu dùng **requests** để đánh giá khả năng đáp ứng tài nguyên. `limits` quy định giới hạn sử dụng khi container chạy; chúng không thay thế requests trong phép tính khả năng đặt Pod. Nếu không có node thỏa các điều kiện, Pod vẫn ở trạng thái chưa được lập lịch và thường có sự kiện `FailedScheduling` giải thích nguyên nhân.

Một khi Pod đã được gán node, scheduler không tự di chuyển Pod đó sang node khác chỉ vì node khác trở nên phù hợp hơn. Nếu Pod cần được chạy lại ở node khác, thường Pod cũ phải kết thúc hoặc bị thay thế; controller tạo Pod mới và scheduler lập lịch cho Pod mới. Pod không phải một tiến trình có thể chuyển nguyên trạng từ node này sang node khác.

## 2. Thực thi: khởi chạy Pod trên node

Sau khi Pod được gán node, kubelet trên node đó chịu trách nhiệm biến khai báo Pod thành các container đang chạy. Kubelet theo dõi API server để nhận các Pod được giao cho node, sau đó phối hợp với các thành phần tại node.

Các công việc tiêu biểu gồm:

1. Chuẩn bị môi trường Pod và các tài nguyên cần thiết, bao gồm cấu hình, Secret và volume được tham chiếu.
2. Yêu cầu container runtime tải image nếu image chưa có sẵn, rồi tạo và khởi chạy container thông qua Container Runtime Interface (CRI). Các runtime phổ biến gồm containerd và CRI-O.
3. Phối hợp với plugin mạng theo CNI để cấu hình kết nối mạng cho Pod và với thành phần lưu trữ phù hợp để gắn volume.
4. Theo dõi trạng thái container, thực hiện các kiểm tra sức khỏe đã khai báo và báo cáo trạng thái Pod về API server.

Kubelet điều phối các thao tác tại node; container runtime trực tiếp quản lý vòng đời container và tiến trình bên trong container. Plugin CNI và thành phần lưu trữ đảm nhiệm các phần việc chuyên biệt về mạng và volume.

### Trạng thái Pod và trạng thái container

Pod phase và trạng thái container mô tả hai mức khác nhau. Các phase chính của Pod gồm:

| Pod phase | Ý nghĩa |
| --- | --- |
| `Pending` | Pod đã được API server chấp nhận nhưng chưa hoàn tất thiết lập để chạy; có thể còn chờ lập lịch, tải image hoặc chuẩn bị tài nguyên |
| `Running` | Pod đã được gán node, các container đã được tạo và ít nhất một container đang chạy, đang khởi động hoặc đang khởi động lại |
| `Succeeded` | Tất cả container đã kết thúc thành công và sẽ không được khởi động lại |
| `Failed` | Tất cả container đã kết thúc và có ít nhất một container kết thúc với lỗi |
| `Unknown` | Control plane không xác định được trạng thái Pod, thường do không liên lạc được với node |

Trong khi đó, mỗi container có thể ở trạng thái `Waiting`, `Running` hoặc `Terminated`. Ví dụ, Pod có thể vẫn ở phase `Pending` trong lúc container ở trạng thái `Waiting` vì image chưa tải được. `CrashLoopBackOff` là trạng thái chờ tăng dần thời gian trước lần khởi động lại container tiếp theo sau nhiều lần lỗi; đây không phải Pod phase.

Các probe ảnh hưởng đến cách kubelet xử lý container và cách hệ thống đánh giá khả năng phục vụ:

- **Startup probe** cho ứng dụng thời gian khởi động dài; các probe liveness và readiness chưa được thực hiện cho đến khi startup probe thành công.
- **Liveness probe** phát hiện container không còn hoạt động đúng; khi probe thất bại liên tiếp vượt ngưỡng, kubelet khởi động lại container theo cấu hình.
- **Readiness probe** cho biết container có sẵn sàng nhận lưu lượng hay chưa. Pod chưa sẵn sàng sẽ không được đưa vào các endpoint phục vụ tương ứng, dù container có thể vẫn đang chạy.

Do đó, `Running` không đồng nghĩa ứng dụng đã sẵn sàng phục vụ. Khi chẩn đoán cần xem cả Pod phase, trạng thái từng container, điều kiện `Ready` và kết quả probe.

## 3. Kiểm soát vòng đời: duy trì trạng thái mong muốn

Kubernetes sử dụng các controller để liên tục đối chiếu trạng thái thực tế với trạng thái mong muốn được khai báo trong API. Một controller quan sát tài nguyên, tính toán phần cần thay đổi và gửi yêu cầu cập nhật qua API server. Quá trình này gọi là **reconciliation loop**.

Ví dụ, Deployment khai báo `replicas: 3`. Deployment controller quản lý ReplicaSet tương ứng; ReplicaSet controller quan sát số Pod hiện có và tạo hoặc xóa Pod để đưa số lượng về ba. Nếu một Pod bị xóa, ReplicaSet có thể tạo Pod thay thế. Pod mới cần được scheduler chọn node và kubelet thực thi như quy trình thông thường.

Các controller có phạm vi vòng đời khác nhau:

| Controller hoặc workload | Cách kiểm soát vòng đời |
| --- | --- |
| Deployment và ReplicaSet | Duy trì số Pod mong muốn, quản lý rollout và thay thế Pod |
| StatefulSet | Quản lý Pod có định danh và thứ tự ổn định, thường kết hợp với lưu trữ bền vững |
| DaemonSet | Duy trì Pod trên các node phù hợp khi cluster thay đổi |
| Job | Theo dõi các Pod thực hiện công việc hữu hạn cho đến khi đạt điều kiện hoàn tất |
| CronJob | Tạo Job theo lịch đã khai báo |
| Horizontal Pod Autoscaler (HPA) | Điều chỉnh số bản sao mục tiêu dựa trên metric và chính sách autoscaling |

Controller quản lý **trạng thái mong muốn**, không trực tiếp khởi chạy container. Scheduler quyết định node cho Pod mới; kubelet thực thi Pod trên node được chọn. Sự phân chia này cho phép một controller quản lý workload mà không cần biết chi tiết cách runtime tạo tiến trình.

### Tự phục hồi, rollout và autoscaling

- **Tự phục hồi:** nếu một Pod do ReplicaSet quản lý bị xóa, controller nhận thấy số Pod thấp hơn mục tiêu và tạo Pod thay thế. Nếu node gặp sự cố, việc đánh dấu node không sẵn sàng, xử lý Pod bị ảnh hưởng và tạo Pod thay thế phụ thuộc vào các cơ chế phát hiện, timeout và chính sách của cluster; không nên giả định Pod mới xuất hiện tức thì.
- **Rollout:** khi Pod template của Deployment thay đổi, Deployment controller tạo ReplicaSet mới và điều chỉnh số Pod giữa phiên bản cũ và mới theo chiến lược cập nhật. Scheduler lập lịch cho các Pod mới; kubelet thực thi chúng. Lệnh rollout khởi tạo hoặc theo dõi quá trình cập nhật, còn controller duy trì tiến trình đạt trạng thái mục tiêu.
- **Autoscaling:** HPA thay đổi số bản sao mong muốn của workload dựa trên metric. Những Pod tăng thêm vẫn phải đi qua scheduler và kubelet. Cluster Autoscaler, nếu được cài đặt và cấu hình, có thể điều chỉnh số node khi Pod không thể được lập lịch do thiếu tài nguyên. HPA và Cluster Autoscaler tác động ở hai cấp khác nhau.

### Kết thúc Pod

Khi Pod bị xóa, API server ghi nhận yêu cầu xóa và thời điểm bắt đầu kết thúc. Kubelet trên node thực hiện quy trình dừng container: chạy `preStop` hook nếu được cấu hình, gửi tín hiệu `SIGTERM`, chờ trong khoảng thời gian grace period và gửi `SIGKILL` nếu tiến trình vẫn chưa dừng. Sau đó tài nguyên gắn với Pod được thu hồi theo cơ chế tương ứng. Việc cập nhật endpoint và trạng thái liên quan diễn ra qua các thành phần điều khiển của cluster và có thể song song với quá trình dừng container.

Trong lúc kết thúc, giao diện dòng lệnh thường hiển thị `Terminating`. Đây là cách thể hiện Pod đang được xóa, không phải một Pod phase chính thức. Nếu Pod thuộc một workload controller, controller có thể tạo Pod thay thế tùy trạng thái mong muốn và chính sách của workload.

## Ví dụ: đọc một Deployment qua ba trách nhiệm

Manifest sau khai báo ba bản sao của một ứng dụng web:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: nginx:1.27
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 3
            periodSeconds: 5
```

Có thể đọc manifest theo từng trách nhiệm:

1. **Kiểm soát vòng đời:** `replicas: 3` yêu cầu Deployment duy trì ba Pod. Selector và label xác định Pod thuộc Deployment.
2. **Lập lịch:** mỗi Pod cần một node có đủ tài nguyên theo requests và thỏa các ràng buộc của cluster. Scheduler quyết định node cho từng Pod.
3. **Thực thi:** kubelet trên từng node tải image, tạo container và theo dõi readiness probe. Container có thể chạy nhưng chưa được xem là sẵn sàng nếu probe chưa thành công.

Nếu cần tăng ứng dụng lên năm bản sao, người vận hành thay đổi `replicas` thành `5`. Controller tạo thêm Pod; scheduler chọn node; kubelet thực thi chúng. Không có thành phần đơn lẻ nào thực hiện toàn bộ ba trách nhiệm.

## Chẩn đoán sự cố theo đúng lớp trách nhiệm

Khi workload không hoạt động như mong đợi, hãy xác định bước nào trong quy trình chưa hoàn tất trước khi thay đổi cấu hình.

| Triệu chứng | Lớp cần kiểm tra trước | Dấu hiệu và lệnh hữu ích |
| --- | --- | --- |
| Pod ở `Pending`, chưa có node | Lập lịch | `kubectl describe pod <pod>`; tìm sự kiện `FailedScheduling`, như thiếu CPU/bộ nhớ, taint hoặc ràng buộc volume |
| Pod đã có node nhưng image không tải được | Thực thi | Kiểm tra `ImagePullBackOff`, tên image, registry, imagePullSecret và sự kiện trong `kubectl describe pod` |
| Container không tạo được hoặc volume mount lỗi | Thực thi | Kiểm tra sự kiện Pod, PVC/PV, quyền truy cập volume và log kubelet/runtime trên node khi có quyền |
| Container liên tục khởi động lại | Thực thi và cấu hình ứng dụng | Dùng `kubectl logs <pod> --previous`, `kubectl describe pod <pod>`; kiểm tra lỗi ứng dụng, probe và giới hạn tài nguyên |
| Container chạy nhưng Pod chưa `Ready` | Thực thi và readiness | Kiểm tra readiness probe, endpoint và trạng thái ứng dụng; không kết luận ứng dụng đã phục vụ chỉ từ phase `Running` |
| Deployment có ít Pod hơn số bản sao mong muốn | Kiểm soát vòng đời | Kiểm tra `kubectl get deployment,replicaset,pods`, sự kiện và trạng thái rollout |
| Pod bị thay thế sau khi node lỗi | Kiểm soát vòng đời và trạng thái node | Kiểm tra `kubectl get nodes`, điều kiện node và các Pod mới được tạo; xác nhận Pod mới đã được lập lịch và sẵn sàng |

Một nhóm lệnh thường dùng để xem trạng thái tổng thể:

```bash
kubectl get deployments,replicasets,pods -o wide
kubectl get nodes
kubectl get events --sort-by=.metadata.creationTimestamp
kubectl describe pod <pod-name>
kubectl logs <pod-name> --all-containers=true
kubectl rollout status deployment/<deployment-name>
```

Nên đọc sự kiện và trạng thái trước, sau đó mới chọn lớp cần điều tra sâu. Ví dụ, sửa readiness probe sẽ không giải quyết được lỗi `FailedScheduling`; tăng số replica cũng không làm một image sai tên tải thành công.

## Những nhầm lẫn thường gặp

- **Pod đã được gán node nghĩa là container đang chạy:** không đúng. Scheduler chỉ gán node; kubelet còn phải chuẩn bị tài nguyên và khởi chạy container.
- **Pod ở phase `Running` nghĩa là ứng dụng sẵn sàng:** không đúng. Cần kiểm tra điều kiện `Ready` và readiness probe.
- **Scheduler tự thay thế Pod khi node lỗi:** không đúng. Scheduler lập lịch cho Pod chưa được gán node; controller quản lý số lượng và tạo Pod thay thế khi cần.
- **Kubelet quản lý số replica của Deployment:** không đúng. Controller quản lý số lượng Pod; kubelet quản lý việc thực thi Pod được giao cho node.
- **Pod có thể chuyển node như một tiến trình đang chạy:** không đúng. Pod đã gán node thường được tạo lại trên node khác thông qua vòng đời của workload.
- **HPA tự thêm node:** không đúng. HPA điều chỉnh số Pod; cơ chế mở rộng node là trách nhiệm của Cluster Autoscaler hoặc hạ tầng tương ứng.

## Tự kiểm tra

**Tình huống 1:** Một Pod mới ở `Pending` và sự kiện cho biết `0/4 nodes are available: Insufficient cpu`. Đây là vấn đề thuộc trách nhiệm nào?

**Tình huống 2:** Pod đã có `NODE`, nhưng container ở `ImagePullBackOff`. Thành phần nào chịu trách nhiệm thực thi Pod và cần kiểm tra điều gì?

**Tình huống 3:** Deployment khai báo ba bản sao. Một Pod bị xóa, sau đó xuất hiện Pod mới với tên và UID khác. Vì sao Pod mới lại cần được lập lịch một lần nữa?

Gợi ý trả lời:

1. Đây là vấn đề lập lịch: không node nào đáp ứng resource request của Pod tại thời điểm scheduler đánh giá.
2. Đây là vấn đề thực thi trên node. Kubelet phối hợp với container runtime; cần kiểm tra image, registry, thông tin xác thực và sự kiện tải image.
3. ReplicaSet controller phát hiện số Pod thấp hơn trạng thái mong muốn và tạo Pod thay thế. Pod mới chưa được gán node nên scheduler phải chọn node cho nó; kubelet sau đó mới thực thi Pod.

Khi phân tích một workload, hãy lần lượt xác định **ai quyết định vị trí**, **ai chạy Pod tại node**, và **ai duy trì trạng thái mong muốn**. Cách phân tách này tạo ra một mô hình tư duy rõ ràng để hiểu scheduling, execution và lifecycle control trong Kubernetes.
