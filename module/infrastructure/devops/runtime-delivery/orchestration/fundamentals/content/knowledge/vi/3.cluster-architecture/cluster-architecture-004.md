# Luồng từ tiếp nhận khai báo đến phân công và chạy workload

Khi người vận hành gửi một manifest Kubernetes, workload không xuất hiện ngay trên một máy bất kỳ. Khai báo phải đi qua API của cluster, được kiểm tra và lưu lại; các controller chuyển khai báo cấp cao thành những đối tượng cần thiết; scheduler chọn node phù hợp; kubelet trên node đó phối hợp với container runtime và các plugin mạng, lưu trữ để tạo môi trường chạy Pod. Sau đó, trạng thái thực tế được báo lại cho control plane để hệ thống tiếp tục đối chiếu với trạng thái mong muốn.

Luồng này là nền tảng của kiến trúc Kubernetes. Nó giải thích cách một yêu cầu khai báo được chuyển thành workload đang chạy, vai trò của từng thành phần trong control plane và node, cũng như cách tìm nguyên nhân khi Pod chưa được tạo, chưa được phân công hoặc chưa sẵn sàng phục vụ.

Trong module **DevOps Orchestration Fundamentals**, người học cần nắm cách cluster điều phối container qua trạng thái mong muốn, scheduling, discovery, lưu trữ và vòng đời workload. Bài học này tập trung vào đường đi của một khai báo từ API đến node thực thi; các năng lực như rollout, tự phục hồi, autoscaling, phân quyền và chẩn đoán sự cố dựa trên chính luồng xử lý đó.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô tả đường đi của một khai báo workload từ client đến API server và kho trạng thái của cluster.
- Giải thích vì sao Deployment controller và ReplicaSet controller tạo ra Pod trước khi scheduler phân công Pod lên node.
- Phân biệt trách nhiệm của API server, etcd, controller manager, scheduler, kubelet và container runtime.
- Trình bày cách kubelet chuẩn bị mạng, lưu trữ, image và container để khởi chạy Pod.
- Đọc trạng thái và sự kiện để xác định workload đang dừng ở giai đoạn nào.

## 1. Nhìn tổng thể luồng xử lý

Kubernetes vận hành theo mô hình khai báo. Người dùng mô tả **trạng thái mong muốn** (desired state), chẳng hạn cần ba bản sao của một dịch vụ web, sử dụng image nào, cần bao nhiêu CPU và bộ nhớ, hoặc phải gắn volume nào. Control plane tiếp nhận khai báo và các controller liên tục tìm cách đưa trạng thái thực tế (actual state) đến gần trạng thái mong muốn.

Một luồng phổ biến khi tạo workload bằng `Deployment` gồm các chặng sau:

1. Client gửi manifest đến API server.
2. API server xác thực danh tính, kiểm tra quyền, áp dụng admission và kiểm tra tính hợp lệ của đối tượng.
3. API server lưu đối tượng đã được chấp nhận vào etcd và trả kết quả cho client.
4. Deployment controller tạo hoặc cập nhật ReplicaSet; ReplicaSet controller tạo các Pod theo số lượng yêu cầu.
5. Scheduler nhận Pod chưa được gán node, đánh giá các node và bind Pod vào một node phù hợp.
6. Kubelet trên node nhận Pod được phân công, chuẩn bị môi trường và yêu cầu container runtime khởi chạy container.
7. Kubelet cập nhật trạng thái Pod và node về API server; các controller tiếp tục theo dõi và điều chỉnh khi cần.

```mermaid
flowchart TD
    A[Manifest tu client] --> B[API server: xac thuc, phan quyen, admission, validation]
    B --> C[Luu doi tuong vao etcd]
    C --> D[Deployment controller]
    D --> E[ReplicaSet controller]
    E --> F[Pod chua duoc gan node]
    F --> G[Scheduler: loc va cham diem node]
    G --> H[Bind Pod vao node]
    H --> I[Kubelet tren node]
    I --> J[Chuan bi volume, mang va image]
    J --> K[Container runtime tao va chay container]
    K --> L[Kubelet cap nhat trang thai]
    L --> M[API server va etcd]
    M --> N[Controller tiep tuc doi chieu trang thai]
    N --> D
```

Các chặng có quan hệ phụ thuộc, nhưng hệ thống không phải một script tuần tự chạy từ đầu đến cuối đúng một lần. Thành phần điều khiển thường sử dụng cơ chế list/watch hoặc informer để quan sát đối tượng, rồi lặp lại hành động khi có thay đổi. Một số bước chuẩn bị tài nguyên có thể diễn ra song song hoặc được thực hiện bởi controller và plugin chuyên trách.

## 2. Client gửi khai báo đến API server

Người vận hành thường tương tác với cluster qua `kubectl`, CI/CD pipeline hoặc một client gọi Kubernetes API trực tiếp. Ví dụ, lệnh sau gửi manifest đến API server:

```bash
kubectl apply -f web.yaml
```

`kubectl` đọc nội dung YAML, xác định API resource và gửi yêu cầu HTTPS đến endpoint của API server. Lệnh `apply` có thể tạo mới hoặc cập nhật đối tượng, tùy trạng thái hiện tại và phương thức apply được sử dụng. API server là cổng giao tiếp trung tâm của cluster: các client và thành phần điều khiển tương tác với trạng thái cluster thông qua API này.

### API server xử lý yêu cầu như thế nào?

Trước khi ghi một đối tượng, API server thực hiện các bước bảo vệ và kiểm tra. Có thể khái quát như sau:

1. **Authentication (xác thực):** xác định client là ai thông qua cơ chế được cấu hình, ví dụ chứng thư client, bearer token hoặc cơ chế tích hợp của nhà cung cấp.
2. **Authorization (phân quyền):** kiểm tra danh tính đó có được phép thực hiện hành động trên resource trong phạm vi tương ứng hay không. RBAC là một cơ chế phân quyền phổ biến.
3. **Admission control:** áp dụng các admission plugin và webhook được cấu hình để từ chối hoặc điều chỉnh yêu cầu theo chính sách. Ví dụ, policy có thể yêu cầu image đến từ registry được phép hoặc bổ sung một số giá trị mặc định.
4. **Validation và xử lý API object:** kiểm tra cấu trúc, kiểu dữ liệu, trường bắt buộc và các ràng buộc của resource; một số trường có thể được defaulting trước khi lưu.
5. **Persistence:** nếu yêu cầu được chấp nhận, API server ghi trạng thái đối tượng vào etcd.

Thứ tự chi tiết bên trong API server có thể bao gồm các bước chuyển đổi, defaulting và kiểm tra theo phiên bản API; danh sách trên mô tả các nhóm trách nhiệm chính để người học hiểu luồng. Một yêu cầu bị từ chối ở authentication, authorization, admission hoặc validation sẽ không tạo ra trạng thái workload tương ứng trong etcd.

### etcd lưu trạng thái cluster

**etcd** là kho key-value phân tán được Kubernetes sử dụng để lưu dữ liệu bền vững của control plane. Khi một Deployment được chấp nhận, API server ghi biểu diễn đối tượng vào etcd. Các thành phần khác không tự ý chỉnh sửa dữ liệu trong etcd; chúng đọc và thay đổi trạng thái thông qua API server.

Điểm này tạo ra một ranh giới quan trọng: API server cung cấp giao diện và thực thi các quy tắc truy cập; etcd lưu trạng thái đã được chấp nhận. `kubectl apply` trả về thành công có nghĩa yêu cầu API đã được chấp nhận và lưu, chứ chưa khẳng định container đã khởi chạy hoặc ứng dụng đã sẵn sàng nhận lưu lượng.

## 3. Controller chuyển khai báo thành workload cụ thể

Một Deployment là đối tượng cấp cao mô tả cách quản lý một nhóm Pod, ví dụ image, số replica và chiến lược cập nhật. Nó không trực tiếp khởi chạy tiến trình trên node. Các controller thực hiện phần việc duy trì những đối tượng cần thiết để đạt trạng thái đó.

### Deployment controller tạo ReplicaSet

Deployment controller theo dõi các Deployment thông qua API server. Khi phát hiện một Deployment mới hoặc một thay đổi cần xử lý, controller tạo hoặc cập nhật **ReplicaSet** tương ứng. ReplicaSet đại diện cho một phiên bản Pod template và có nhiệm vụ duy trì số Pod khớp với số replica được yêu cầu.

Khi cập nhật image hoặc Pod template, Deployment controller có thể tạo ReplicaSet mới và điều chỉnh số lượng Pod giữa ReplicaSet cũ và mới theo chiến lược rollout, chẳng hạn `RollingUpdate`. Cơ chế này cho phép cập nhật theo từng bước và theo dõi tiến độ.

### ReplicaSet controller tạo Pod

ReplicaSet controller so sánh số Pod đang được quản lý với số replica mong muốn. Nếu thiếu Pod, controller gửi yêu cầu tạo Pod mới qua API server. Nếu thừa Pod, controller điều chỉnh số lượng theo khai báo. Pod mới được lưu trong API và thường chưa có `spec.nodeName`; nghĩa là Pod đã tồn tại trong cluster nhưng chưa được scheduler gán vào node.

Với một Pod được tạo trực tiếp, không thông qua Deployment, scheduler vẫn có thể phân công Pod đó. Tuy nhiên, Pod độc lập không tự có Deployment controller hoặc ReplicaSet controller duy trì số bản sao. Nếu Pod bị xóa, cần một controller cấp cao hoặc người vận hành tạo lại.

### Vì sao controller không trực tiếp chạy container?

Controller quản lý đối tượng và trạng thái thông qua Kubernetes API. Chúng không cần biết chi tiết lệnh hệ điều hành để tạo tiến trình trên từng máy. Việc chạy container thuộc trách nhiệm của node, nơi kubelet phối hợp với container runtime. Sự tách biệt này giúp control plane quản lý trạng thái toàn cluster trong khi từng node tự thực hiện workload được giao.

## 4. Scheduler chọn node cho Pod

Pod mới được tạo thường chưa được gán node. **kube-scheduler** theo dõi các Pod đang chờ lập lịch và chọn node phù hợp. Scheduler không khởi chạy container; nó quyết định Pod sẽ được chạy ở đâu và ghi kết quả phân công thông qua API server.

### Scheduling queue

Scheduler nhận biết Pod chưa được lập lịch qua cơ chế watch. Pod được đưa vào hàng đợi để xử lý. Một Pod có thể được đưa trở lại hàng đợi khi tài nguyên hoặc trạng thái cluster thay đổi, ví dụ node mới xuất hiện hoặc một Pod khác giải phóng tài nguyên.

### Filter: loại node không phù hợp

Trong giai đoạn filter, scheduler đánh giá các node có thể nhận Pod và loại những node không thỏa điều kiện. Các điều kiện thường gặp gồm:

- CPU và bộ nhớ khả dụng dựa trên tài nguyên đã được yêu cầu (requests) và phần tài nguyên node có thể cấp phát.
- `nodeSelector`, node affinity và các ràng buộc placement.
- Taints trên node và tolerations của Pod.
- Ràng buộc topology spread, cổng host đã sử dụng hoặc điều kiện của volume.
- Các plugin scheduling và chính sách bổ sung được cấu hình trong cluster.

Nếu không có node nào thỏa tất cả điều kiện, Pod vẫn ở trạng thái `Pending` và chưa được gán node. Scheduler không tự làm cho node có thêm CPU hay bộ nhớ. Người vận hành cần xem sự kiện để biết điều kiện nào khiến Pod không thể được lập lịch.

### Score: xếp hạng các node còn lại

Sau khi lọc, scheduler chấm điểm các node đủ điều kiện bằng một hoặc nhiều scoring plugin. Điểm số phản ánh các mục tiêu như phân bố workload, cân bằng tài nguyên hoặc tuân thủ topology. Node có điểm phù hợp nhất được chọn theo kết quả của thuật toán và cấu hình scheduler.

Điểm số không có nghĩa scheduler luôn chọn node đang ít tải nhất theo một chỉ số duy nhất. Quyết định là kết quả tổng hợp của các plugin và trọng số được cấu hình.

### Bind: ghi node được chọn vào Pod

Khi đã chọn node, scheduler gửi thao tác bind qua API server. Pod được cập nhật với thông tin node đích, thường thể hiện qua `spec.nodeName`. Từ thời điểm đó, kubelet trên node được chọn có thể nhận ra Pod thuộc trách nhiệm thực thi của mình.

```mermaid
flowchart TD
    A[Pod chua co node] --> B[Scheduling queue]
    B --> C[Filter: loai node khong dat dieu kien]
    C --> D{Con node phu hop?}
    D -->|Khong| E[Cho va thu lai khi dieu kien thay doi]
    E --> B
    D -->|Co| F[Score: cham diem node]
    F --> G[Chon node]
    G --> H[Bind qua API server]
    H --> I[Pod co nodeName]
    I --> J[Kubelet tren node tiep nhan]
```

Scheduler có thể sử dụng các extension point khác như reserve, permit, pre-bind và post-bind để phối hợp với plugin. Một số trường hợp còn có thể kích hoạt preemption nếu chính sách cho phép. Với người mới học, cần nắm chắc chu trình cốt lõi: xếp hàng, lọc node, chấm điểm, chọn node và bind.

## 5. Kubelet và container runtime khởi chạy Pod

Sau khi Pod được bind vào một node, **kubelet** trên node đó theo dõi Pod thông qua API server. Kubelet là agent chịu trách nhiệm bảo đảm các Pod được giao cho node có thể chạy theo Pod specification. Kubelet không phải scheduler: nó thực thi yêu cầu đã được phân công.

Để chạy một Pod, kubelet cần phối hợp nhiều thành phần và kiểm tra các điều kiện liên quan.

### Chuẩn bị volume và cấu hình

Nếu Pod sử dụng persistent volume, quy trình attach và mount có thể cần các controller storage và CSI driver. Phần điều khiển có thể gắn volume với node; CSI node plugin hỗ trợ thao tác stage hoặc publish volume vào vị trí mà Pod sử dụng. Với volume dạng ephemeral hoặc projected volume, kubelet chuẩn bị dữ liệu theo cơ chế tương ứng.

ConfigMap và Secret được cung cấp dưới dạng biến môi trường hoặc file mount theo khai báo. Kubelet phải có khả năng lấy dữ liệu cần thiết và đáp ứng các yêu cầu quyền truy cập. Nếu volume chưa sẵn sàng hoặc không mount được, Pod có thể chưa khởi chạy container.

### Tạo Pod sandbox và cấu hình mạng

Container trong cùng một Pod chia sẻ network namespace và có thể giao tiếp qua `localhost`. Container runtime tạo môi trường sandbox cho Pod. Trong cấu hình Kubernetes phổ biến, runtime phối hợp với plugin mạng theo chuẩn **Container Network Interface (CNI)** để thiết lập giao diện, địa chỉ IP và tuyến mạng cần thiết cho Pod.

Kubernetes không tự định nghĩa một cách triển khai mạng duy nhất. CNI plugin do cluster cài đặt quyết định cách cấp địa chỉ IP, định tuyến và thực thi chính sách mạng. Vì vậy, Pod có thể đã được scheduler gán node nhưng vẫn chưa sẵn sàng nếu bước thiết lập sandbox hoặc mạng thất bại.

### Tải image và tạo container

Kubelet giao tiếp với container runtime thông qua **Container Runtime Interface (CRI)**. Runtime có thể là containerd, CRI-O hoặc một runtime tương thích CRI khác. Tùy trạng thái image trên node và `imagePullPolicy`, runtime tải image từ registry hoặc dùng image đã có.

Sau khi môi trường Pod và các dependency cần thiết đã sẵn sàng, runtime tạo và khởi chạy container theo cấu hình trong Pod specification: command, arguments, environment, volume mount, port, security context và các thiết lập liên quan.

Kubelet theo dõi vòng đời container và xử lý các chính sách restart. Nếu tiến trình trong container kết thúc và chính sách cho phép khởi động lại, kubelet yêu cầu runtime thực hiện. Nếu Pod bị xóa hoặc thay đổi theo vòng đời workload, kubelet phối hợp dừng container và giải phóng tài nguyên liên quan.

### Readiness và liveness

Container chạy không đồng nghĩa Pod đã sẵn sàng nhận lưu lượng. `readinessProbe` kiểm tra khả năng phục vụ của container; kết quả này ảnh hưởng đến trạng thái Ready của Pod và việc đưa Pod vào các endpoint phục vụ Service. `livenessProbe` giúp phát hiện tiến trình bị kẹt hoặc không còn hoạt động đúng theo điều kiện kiểm tra, từ đó kubelet có thể khởi động lại container. `startupProbe` có thể được dùng để dành thời gian khởi động cho ứng dụng trước khi áp dụng các probe khác.

Các probe phải phản ánh đúng khả năng của ứng dụng. Nếu readiness quá nghiêm ngặt, Pod có thể không nhận lưu lượng dù ứng dụng vẫn hoạt động; nếu liveness kiểm tra một dependency tạm thời bị lỗi, container có thể bị restart liên tục không cần thiết.

## 6. Trạng thái được báo lại và vòng reconciliation tiếp tục

Kubelet gửi thông tin trạng thái Pod và node về API server. Thông tin có thể gồm phase của Pod, điều kiện Ready, trạng thái từng container, số lần restart và lý do chờ hoặc thất bại. Node cũng gửi heartbeat và trạng thái sức khỏe để control plane biết node còn hoạt động hay không.

Các controller khác tiếp tục quan sát dữ liệu này. Ví dụ:

- ReplicaSet controller kiểm tra số Pod tồn tại để duy trì replica.
- Deployment controller theo dõi tiến độ rollout và trạng thái các ReplicaSet.
- EndpointSlice controller cập nhật danh sách endpoint dựa trên Pod phù hợp và điều kiện sẵn sàng.
- Node controller theo dõi tình trạng node và phản ứng khi node mất heartbeat theo các chính sách của cluster.

Nhờ vậy, trạng thái được báo về không chỉ phục vụ màn hình `kubectl get`. Nó là đầu vào cho các quyết định điều khiển tiếp theo. Nếu một Pod bị xóa, ReplicaSet controller có thể tạo Pod thay thế. Pod mới lại đi qua scheduler và kubelet như luồng ban đầu.

Một số trạng thái cần phân biệt:

| Trạng thái/biểu hiện | Ý nghĩa | Bước nên kiểm tra |
|---|---|---|
| Đối tượng Deployment đã tạo | API server đã nhận và lưu khai báo | ReplicaSet và sự kiện của Deployment |
| Pod `Pending` | Pod đã được tạo nhưng chưa hoàn tất giai đoạn chờ; có thể chưa được schedule hoặc đã có node nhưng còn chờ chuẩn bị môi trường | `spec.nodeName`, Events, tài nguyên, volume, image và mạng |
| Pod đã có node nhưng container chưa chạy | Scheduler đã bind Pod; node đang chuẩn bị hoặc gặp lỗi khi thực thi | Kubelet events, volume, CNI, image pull và runtime |
| Pod `Running` nhưng chưa `Ready` | Container đang chạy hoặc đã khởi động nhưng chưa đạt điều kiện sẵn sàng | Readiness probe, log và dependency của ứng dụng |
| Container hiển thị `CrashLoopBackOff` | Container liên tục thoát và được thử khởi động lại với khoảng lùi; đây là trạng thái chờ của container, không phải Pod phase | Exit code, log lần chạy trước, cấu hình và liveness probe |
| Pod `Ready` | Pod đã vượt qua điều kiện readiness hiện tại | Kiểm tra Service, EndpointSlice và đường đi lưu lượng |

`Running` là phase của Pod, còn `Ready` là một condition. Hai khái niệm không đồng nghĩa. Một Pod có thể ở phase `Running` nhưng vẫn chưa Ready và vì vậy chưa được đưa vào endpoint phục vụ Service theo cấu hình thông thường.

## 7. Ví dụ thực hành: theo dõi một Deployment từ khai báo đến node

Giả sử cần chạy hai bản sao của dịch vụ `catalog`. Manifest sau mô tả Deployment với image, cổng, tài nguyên và readiness probe:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  labels:
    app: catalog
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.1.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: 1
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            initialDelaySeconds: 3
            periodSeconds: 5
```

Áp dụng khai báo:

```bash
kubectl apply -f catalog.yaml
```

Kiểm tra các đối tượng được tạo và tiến độ rollout:

```bash
kubectl get deployment catalog
kubectl get replicasets -l app=catalog
kubectl get pods -l app=catalog -o wide
kubectl rollout status deployment/catalog
```

Lệnh `-o wide` hiển thị node được gán cho từng Pod. Nếu Pod chưa chạy, xem chi tiết và sự kiện:

```bash
kubectl describe pod <pod-name>
kubectl get events --sort-by=.lastTimestamp
```

Khi Pod đã chạy, xem log của container:

```bash
kubectl logs <pod-name> -c catalog
```

Nếu container đã restart và cần xem log của lần chạy trước:

```bash
kubectl logs <pod-name> -c catalog --previous
```

Các lệnh trên giúp xác định vị trí của Pod trong luồng:

- Không có Deployment: xem lại namespace, tên resource, quyền truy cập và kết quả `kubectl apply`.
- Có Deployment nhưng không có ReplicaSet hoặc Pod: xem trạng thái và Events của Deployment; kiểm tra controller manager và admission/policy liên quan.
- Có Pod nhưng chưa có node: xem Events để xác định scheduler không tìm được node phù hợp hay có ràng buộc tài nguyên.
- Pod đã có node nhưng chưa khởi chạy: xem sự kiện kubelet, volume, CNI, registry và container runtime.
- Container chạy nhưng Pod chưa Ready: xem readiness probe, log và dependency mà ứng dụng cần để phục vụ.

## 8. Phân biệt các thành phần theo trách nhiệm

| Thành phần | Vị trí | Trách nhiệm chính trong luồng |
|---|---|---|
| `kubectl` hoặc CI/CD client | Bên ngoài cluster | Gửi khai báo và truy vấn trạng thái qua API |
| kube-apiserver | Control plane | Cung cấp API, xác thực, phân quyền, admission, validation và truy cập trạng thái |
| etcd | Control plane | Lưu dữ liệu bền vững của cluster |
| kube-controller-manager | Control plane | Chạy các controller như Deployment, ReplicaSet và Node controller |
| kube-scheduler | Control plane | Chọn node và bind Pod chưa được phân công |
| kubelet | Mỗi node | Theo dõi Pod được giao, điều phối việc tạo/chạy container và báo trạng thái |
| Container runtime | Mỗi node | Tạo sandbox, tải image và quản lý container qua CRI |
| CNI plugin | Mạng của node/cluster | Thiết lập kết nối mạng cho Pod theo triển khai của cluster |
| CSI driver | Lớp lưu trữ | Hỗ trợ attach, mount và cung cấp volume cho Pod |

`kube-proxy` hoặc một data plane thay thế thường đảm nhiệm việc thực thi đường đi lưu lượng cho Service. Thành phần này không phải là scheduler và cũng không tạo container. Tương tự, CNI và CSI giải quyết các phần việc chuyên biệt trong quá trình chuẩn bị môi trường Pod, không thay thế API server hoặc controller.

## 9. Các điểm lỗi thường gặp dọc theo luồng

Một cách chẩn đoán hiệu quả là xác định chặng cuối cùng đã hoàn tất và chặng tiếp theo đang bị chặn. Các biểu hiện dưới đây thường giúp thu hẹp phạm vi điều tra:

| Triệu chứng | Chặng có thể gặp vấn đề | Dấu hiệu cần tìm |
|---|---|---|
| `kubectl apply` trả về Forbidden | Authorization | Danh tính client và RBAC role/binding |
| Admission webhook từ chối yêu cầu | Admission control | Nội dung lỗi, policy và trạng thái webhook |
| Deployment tồn tại nhưng không có Pod | Controller/reconciliation | Events, ReplicaSet, controller manager và quota |
| Pod Pending, chưa có node | Scheduling | Insufficient CPU/memory, taint, affinity, PVC hoặc topology constraint |
| Pod đã có node nhưng báo `ImagePullBackOff` | Kubelet/runtime và registry | Image name/tag, pull secret, quyền và kết nối registry |
| Pod báo lỗi mount volume | Storage/CSI | PVC/PV, attach, mount, quyền và log CSI driver |
| Pod sandbox hoặc network setup lỗi | Runtime/CNI | Log runtime, cấu hình CNI, IPAM và kết nối node |
| Container thoát liên tục | Ứng dụng/runtime | Exit code, command, environment, log và probe |
| Pod Running nhưng chưa Ready | Readiness và ứng dụng | Probe path/port, thời gian khởi động, dependency và log |

Các triệu chứng là chỉ dấu để bắt đầu kiểm tra, không phải kết luận cuối cùng. Một lỗi ở lớp dưới có thể tạo ra biểu hiện ở lớp trên. Ví dụ, CNI không cấp được IP có thể khiến Pod sandbox không hoàn tất; kubelet không thể đưa container vào trạng thái hoạt động; cuối cùng người dùng thấy Pod chưa Ready.

## 10. Nguyên tắc vận hành cần ghi nhớ

- **API server là điểm giao tiếp trung tâm.** Client và controller sử dụng API để đọc hoặc thay đổi trạng thái; không thao tác trực tiếp với etcd trong quy trình vận hành thông thường.
- **Lưu được khai báo chưa có nghĩa workload đã chạy.** Phản hồi thành công từ API server xác nhận đối tượng được chấp nhận và lưu, còn scheduling và thực thi vẫn diễn ra sau đó.
- **Controller tạo đối tượng, scheduler phân công, kubelet thực thi.** Ba trách nhiệm này tách biệt và phối hợp qua API server.
- **Scheduler chọn node theo điều kiện và chính sách.** Requests, affinity, taints/tolerations, topology và volume có thể ảnh hưởng quyết định; giới hạn CPU/bộ nhớ không thay thế requests trong phép tính tài nguyên scheduling.
- **Node chịu trách nhiệm biến Pod specification thành tiến trình thực tế.** Kubelet phối hợp runtime, mạng và lưu trữ; một Pod đã được bind vẫn có thể thất bại trong quá trình chuẩn bị.
- **Trạng thái thực tế quay lại control plane.** Các controller dùng thông tin mới để tiếp tục reconciliation, tự phục hồi và cập nhật tiến độ.
- **Quan sát theo từng chặng.** Dùng trạng thái, Events, log và thông tin node để tìm chặng bị chặn thay vì chỉ nhìn phase của Pod.

Khi nắm rõ luồng từ API đến node, người vận hành có thể giải thích vì sao một manifest hợp lệ vẫn chưa tạo ra ứng dụng sẵn sàng, xác định đúng thành phần cần kiểm tra và hiểu cách Kubernetes duy trì workload theo trạng thái mong muốn.
