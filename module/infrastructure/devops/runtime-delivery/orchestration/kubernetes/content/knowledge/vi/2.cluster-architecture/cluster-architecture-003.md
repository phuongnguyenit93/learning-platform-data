# kube-scheduler và quyết định đặt Pod lên node

## Mục tiêu học tập

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học tìm hiểu cách Kubernetes duy trì **trạng thái mong muốn** của workload, từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling, đồng thời thực hành triển khai, cập nhật, giám sát và xử lý sự cố an toàn. Bài này tập trung vào một quyết định then chốt của kiến trúc cụm: **Pod mới sẽ chạy trên node nào?**

Sau khi học, bạn có thể:

- Giải thích vai trò của `kube-scheduler` trong control plane và phân biệt **lập lịch** với **chạy container**.
- Mô tả quá trình từ Pod chưa có `spec.nodeName` đến khi được gán node: **xếp hàng → lọc node (Filter) → chấm điểm (Score) → gán node (Bind)**.
- Phân biệt điều kiện bắt buộc và ưu tiên mềm khi dùng resource requests, node selector/affinity, taints/tolerations, topology spread và ràng buộc lưu trữ.
- Đọc sự kiện `FailedScheduling`, tìm nguyên nhân Pod chưa được gán node và đề xuất hướng xử lý phù hợp.
- Hiểu giới hạn của scheduler và mối liên hệ với preemption, kubelet, Deployment và autoscaler.

## 1. kube-scheduler nằm ở đâu trong kiến trúc cụm?

`kube-scheduler` là thành phần của **control plane** chịu trách nhiệm chọn node cho các Pod cần được lập lịch. Thông thường, một Deployment/ReplicaSet, Job hoặc người dùng tạo Pod thông qua Kubernetes API; Pod xuất hiện trong API server nhưng **chưa có `spec.nodeName`**. Scheduler quan sát các Pod phù hợp với tên scheduler của mình và tìm node có thể đáp ứng yêu cầu của Pod.

Khi chọn được node, scheduler thực hiện thao tác **binding** qua API server để ghi nhận node đích. Từ đó, **kubelet trên node được chọn** quan sát Pod, phối hợp với container runtime, mạng và volume để khởi chạy workload. Scheduler **không** tự chạy container, không tạo ReplicaSet và cũng không tự bổ sung node cho cụm.

```mermaid
flowchart TD
    A["Người dùng hoặc controller tạo Pod"] --> B["API server lưu Pod chưa có nodeName"]
    B --> C["kube-scheduler: hàng đợi lập lịch"]
    C --> D{"Filter: có node hợp lệ?"}
    D -- "Không" --> E["Pod tiếp tục chờ; sự kiện FailedScheduling"]
    E --> C
    D -- "Có" --> F["Score: xếp hạng các node hợp lệ"]
    F --> G["Chọn node và Bind qua API server"]
    G --> H["Pod có spec.nodeName"]
    H --> I["Kubelet trên node chuẩn bị và chạy container"]
```

**Điểm phân biệt quan trọng:** Pod ở trạng thái `Pending` không nhất thiết còn đang chờ scheduler. Một Pod có `spec.nodeName` rồi nhưng đang tải image, gắn volume hoặc khởi tạo container vẫn có thể ở `Pending`. Vì vậy, cần kiểm tra **đã được gán node hay chưa** trước khi kết luận đây là lỗi scheduling.

### Trạng thái mong muốn liên quan đến scheduling

Giả sử Deployment yêu cầu ba replica. Controller tương ứng bảo đảm số lượng Pod theo ý định đã khai báo; scheduler quyết định nơi đặt **từng Pod mới**; kubelet thực thi Pod trên node đã chọn. Nếu một Pod bị xóa và controller tạo Pod thay thế, Pod mới sẽ được scheduler đánh giá lại. Scheduler mặc định **không liên tục di chuyển Pod đang chạy** để cân bằng tải mỗi khi mức sử dụng tài nguyên thay đổi.

## 2. Scheduler dựa vào những thông tin nào?

Quyết định đặt Pod không đơn thuần là chọn máy còn nhiều CPU. Scheduler phải xét đồng thời **yêu cầu của Pod**, **trạng thái/tài nguyên của node** và **các quy tắc phân bố workload**.

| Nhóm thông tin | Câu hỏi scheduler cần trả lời | Ví dụ |
| --- | --- | --- |
| Tài nguyên | Node còn đủ phần tài nguyên có thể cấp phát theo **requests** không? | `cpu: 500m`, `memory: 512Mi`, số Pod tối đa, ephemeral storage hoặc tài nguyên mở rộng |
| Tình trạng node | Node có sẵn sàng và được phép nhận Pod mới không? | Node `Ready`, không bị `cordon`, điều kiện/taint liên quan |
| Vị trí bắt buộc | Pod được phép chạy trên node nào? | `nodeSelector`, `requiredDuringSchedulingIgnoredDuringExecution` trong node affinity |
| Taints và tolerations | Pod có chấp nhận ràng buộc được đặt trên node không? | Node có taint `dedicated=platform:NoSchedule` |
| Phân bố và quan hệ Pod | Pod có cần ở gần, cách xa hay trải đều các Pod khác không? | Pod affinity/anti-affinity, `topologySpreadConstraints` |
| Networking | Cổng trên host có xung đột không? | Hai Pod cùng yêu cầu một `hostPort` trên một node |
| Lưu trữ | Volume có thể gắn và sử dụng tại node đó không? | Local PersistentVolume, zone của volume, `volumeBindingMode: WaitForFirstConsumer` |
| Ưu tiên mềm | Trong các node hợp lệ, node nào phù hợp hơn với mục tiêu phân bố? | Preferred node affinity, spread, cấu hình các plugin chấm điểm |

### 2.1. Requests khác với mức sử dụng thực tế

Kubernetes lập lịch dựa chủ yếu trên **tài nguyên đã yêu cầu** (`resources.requests`), so với **Allocatable** của node và phần requests của những Pod đã được tính trên node. `Allocatable` là mức có thể cấp cho Pod sau khi trừ phần tài nguyên dành cho hệ thống, vì thế có thể nhỏ hơn `Capacity` vật lý.

Ví dụ một node có `Allocatable CPU = 4000m` và các Pod đã đặt trên đó yêu cầu tổng cộng `3000m` CPU. Với Pod mới yêu cầu `1500m` CPU, node này **không đạt điều kiện tài nguyên**, dù biểu đồ sử dụng CPU tức thời có thể đang rất thấp:

```text
CPU khả dụng cho yêu cầu mới = Allocatable - tổng requests đã tính
                              = 4000m - 3000m
                              = 1000m

Pod mới yêu cầu 1500m > 1000m  →  không đủ CPU để lập lịch
```

- `requests` giúp scheduler quyết định khả năng đặt Pod; `limits` chủ yếu giới hạn việc tiêu thụ tài nguyên khi chạy. Nếu không khai báo request, giá trị có thể được mặc định hóa theo limit hoặc chính sách admission của namespace.
- Scheduler tính nhu cầu tài nguyên ở **cấp Pod**, có xét quy tắc riêng cho application containers, init containers, Pod overhead và các tài nguyên được hỗ trợ; không nên chỉ cộng cơ học mọi trường `requests`.
- `kubectl top nodes` phản ánh mức sử dụng đo được; `kubectl describe node` cho thấy thông tin `Allocatable` và `Allocated resources`. Hai góc nhìn này trả lời **hai câu hỏi khác nhau**.

### 2.2. Ràng buộc cứng và sở thích mềm

Một **ràng buộc cứng** có thể loại bỏ node ngay trong bước lọc. Một **ưu tiên mềm** chỉ ảnh hưởng xếp hạng giữa các node đã vượt qua bước lọc.

| Cấu hình | Ý nghĩa đối với scheduler |
| --- | --- |
| `nodeSelector` | Điều kiện bắt buộc: node phải có đầy đủ nhãn và giá trị yêu cầu. |
| `nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution` | Quy tắc chọn node bắt buộc, biểu đạt phong phú hơn `nodeSelector`. |
| `nodeAffinity.preferredDuringSchedulingIgnoredDuringExecution` | Sở thích có trọng số; nếu không khớp vẫn có thể đặt Pod. |
| `podAffinity/podAntiAffinity` | Có cả dạng `required` và `preferred`, xét quan hệ với Pod khác theo topology. |
| `topologySpreadConstraints` | `DoNotSchedule` đặt ràng buộc phân bố cứng; `ScheduleAnyway` là ưu tiên mềm. |
| Taint `NoSchedule` | Loại node có taint nếu Pod không có toleration phù hợp. |
| Taint `PreferNoSchedule` | Cố gắng tránh node, nhưng có thể vẫn sử dụng. |
| Taint `NoExecute` | Ảnh hưởng cả việc nhận Pod mới và khả năng tồn tại của Pod đang chạy nếu không toleration. |

**Toleration không phải lệnh “đặt Pod lên node này”.** Nó chỉ cho phép Pod *không bị loại vì taint tương ứng*; Pod vẫn phải đáp ứng mọi điều kiện khác. Muốn giới hạn chính xác nhóm node, kết hợp nhãn/affinity phù hợp với taints/tolerations.

Với các quy tắc `...IgnoredDuringExecution`, điều kiện được áp dụng ở thời điểm lập lịch; việc nhãn node thay đổi sau đó **không tự động khiến scheduler chuyển Pod sang node khác**.

## 3. Một chu kỳ lập lịch diễn ra thế nào?

Về mặt khái niệm, quyết định cho một Pod mới có bốn bước chính: **Queue → Filter → Score → Bind**. Kubernetes hiện đại triển khai các bước này qua **Scheduling Framework** với những extension point cho plugin. Danh sách plugin mặc định và cách tính điểm có thể thay đổi theo phiên bản/cấu hình cụm.

### Bước 1 — Nhận Pod cần lập lịch

Scheduler theo dõi các Pod chưa được gán node và được chọn bởi `spec.schedulerName`. Nếu không cấu hình tên scheduler khác, Pod thường dùng `default-scheduler`. Scheduler lưu Pod cần xử lý trong hàng đợi và dùng bộ nhớ đệm về node/Pod để ra quyết định.

Một Pod có `spec.schedulingGates` chưa được gỡ sẽ **chưa đi vào quy trình chọn node**, dù nhìn từ bên ngoài nó vẫn chưa được gán node. Đây là cơ chế chủ động trì hoãn scheduling, không nhất thiết là thiếu tài nguyên.

### Bước 2 — Filter: loại bỏ node không đáp ứng điều kiện

Các plugin kiểm tra những node khả thi, thường gồm:

- `NodeUnschedulable`: node đã bị đánh dấu không nhận thêm Pod, ví dụ sau `kubectl cordon`.
- `NodeResourcesFit`: tài nguyên còn có thể phân bổ đủ cho yêu cầu của Pod.
- `NodeAffinity`: node đáp ứng `nodeSelector` và node affinity bắt buộc.
- `TaintToleration`: Pod chịu được những taint cần thiết trên node.
- `NodePorts`, `PodTopologySpread`, `InterPodAffinity`, `VolumeBinding` và các kiểm tra liên quan khác tùy cấu hình.

Nếu **không node nào vượt qua Filter**, Pod chưa thể được binding. Scheduler thường phát sự kiện `Warning / FailedScheduling` mô tả nguyên nhân, rồi thử lại khi điều kiện thay đổi. Những trường hợp phù hợp có thể đi qua bước **PostFilter/preemption** trước khi tiếp tục chờ.

### Bước 3 — Score: xếp hạng các node hợp lệ

Khi có nhiều node vượt qua Filter, các plugin chấm điểm từng ứng viên theo chiến lược của cụm: phân bổ tài nguyên, affinity ưu tiên, trải đều theo topology, vị trí image, hoặc những tiêu chí đã cấu hình. Điểm được chuẩn hóa/tổng hợp theo trọng số plugin để scheduler chọn ứng viên.

**Không có quy tắc chung rằng scheduler luôn chọn node ít CPU nhất hoặc node có tải thực tế thấp nhất.** Một node có nhiều tài nguyên trống có thể không được ưu tiên nếu các plugin/trọng số và quy tắc phân bố đang hướng đến lựa chọn khác. Khi các node có điểm ngang nhau, không nên dựa vào thứ tự node cố định.

### Bước 4 — Reserve, Bind và bàn giao cho kubelet

Sau khi chọn node, framework có thể trải qua các bước như **Reserve → Permit → PreBind → Bind → PostBind**; nếu lỗi, có cơ chế hoàn tác phần dự trữ tạm thời. Thao tác Bind ghi nhận việc gán Pod vào node thông qua API server. Sau đó kubelet mới bắt đầu các hoạt động triển khai thực tế như chuẩn bị sandbox, mạng, mount volume, kéo image và khởi chạy container.

Trong hệ thống thực tế, scheduling còn có các nhánh thử lại, chờ, kiểm tra lại và xử lý xung đột do trạng thái cluster thay đổi. Sơ đồ bốn bước là **mô hình tư duy**, không phải danh sách đầy đủ mọi hook nội bộ.

## 4. Tình huống minh họa: vì sao Pod được đặt lên node B?

Giả sử ba node đều đang `Ready`. Các số dưới đây là **Allocatable** và tổng requests đã được tính trên từng node, không phải số đo sử dụng tức thời:

| Node | CPU Allocatable / đã request | Memory Allocatable / đã request | Ràng buộc khác |
| --- | --- | --- | --- |
| `node-a` | `4000m / 3000m` | `8Gi / 6Gi` | Không có taint liên quan |
| `node-b` | `4000m / 2000m` | `8Gi / 3Gi` | Không có taint liên quan |
| `node-c` | `8000m / 1000m` | `16Gi / 2Gi` | `dedicated=batch:NoSchedule` |

Pod `api` cần:

```yaml
resources:
  requests:
    cpu: "1500m"
    memory: "4Gi"
```

Pod không khai báo toleration cho taint `dedicated=batch`. Khi lọc:

1. **`node-a` bị loại:** chỉ còn `1000m` CPU và `2Gi` memory theo requests, đều không đủ.
2. **`node-b` hợp lệ:** còn `2000m` CPU và `5Gi` memory, không có taint chặn Pod.
3. **`node-c` bị loại:** dư tài nguyên nhưng có taint `NoSchedule` chưa được toleration.

Kết quả: **`node-b` là ứng viên duy nhất**, nên bước Score không còn lựa chọn cạnh tranh. Nếu thêm toleration phù hợp, `node-c` có thể trở thành ứng viên; khi đó node nào được chọn còn phụ thuộc các plugin Score và cấu hình scheduler.

Ví dụ này minh họa hai nguyên tắc: **đủ tài nguyên là điều kiện cần, chưa phải điều kiện đủ**; và **Filter quyết định tập ứng viên trước khi Score lựa chọn giữa các ứng viên**.

## 5. Thực hành quan sát một quyết định scheduling

Thực hành trên **cluster lab** có ít nhất một node `Ready` và quyền xem Pod/sửa nhãn node. Chỉ đổi nhãn của node dành cho lab để tránh ảnh hưởng workload dùng nhãn đó trong cụm chia sẻ.

### 5.1. Tạo Pod với điều kiện nodeSelector

Tạo file `scheduler-demo.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: scheduler-demo
  labels:
    app: scheduler-demo
spec:
  nodeSelector:
    lab.example.com/scheduler: "enabled"
  containers:
    - name: web
      image: nginx:1.27-alpine
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "250m"
          memory: "128Mi"
```

Nhãn `lab.example.com/scheduler=enabled` là điều kiện **bắt buộc**. Để nhìn rõ quá trình Filter, trước hết bảo đảm chưa có node nào trong lab mang cặp nhãn/giá trị này:

```bash
kubectl get nodes -L lab.example.com/scheduler
kubectl apply -f scheduler-demo.yaml
kubectl get pod scheduler-demo -o wide
kubectl describe pod scheduler-demo
```

Nếu không node nào khớp nhãn, Pod sẽ chưa có node được chọn. Trong phần `Events` của `kubectl describe pod`, bạn có thể thấy thông báo kiểu:

```text
Warning  FailedScheduling  ...  0/N nodes are available:
N node(s) didn't match Pod's node affinity/selector
```

Thông điệp thực tế thay đổi theo cluster và có thể liệt kê **nhiều nguyên nhân đồng thời**; chẳng hạn node cũng thiếu CPU hoặc có taint không được toleration.

### 5.2. Làm cho một node đủ điều kiện

Thay `<TEN_NODE_LAB>` bằng **tên node dành riêng cho lab**:

```bash
kubectl label node <TEN_NODE_LAB> lab.example.com/scheduler=enabled
kubectl get nodes -L lab.example.com/scheduler
kubectl get pod scheduler-demo -o wide
kubectl describe pod scheduler-demo
```

Scheduler sẽ có cơ hội thử lại. Nếu node đó còn đủ requests và đáp ứng mọi ràng buộc khác, Pod sẽ được gán vào node. Theo dõi sự khác biệt giữa:

- **Trước khi được gán:** `NODE` là `<none>` trong bảng Pod; `spec.nodeName` chưa có giá trị.
- **Sau khi được gán:** `NODE` hiện tên node; `Events` thường có `Normal / Scheduled`; kubelet tiếp quản việc khởi chạy container.

Có thể kiểm tra trực tiếp kết quả binding:

```bash
kubectl get pod scheduler-demo -o jsonpath='{.spec.nodeName}'
kubectl get pod scheduler-demo -o yaml
```

Nếu đã có `spec.nodeName` nhưng Pod chưa `Running`, hãy điều tra sự kiện về image, volume, networking hoặc container runtime; đây có thể không còn là lỗi chọn node.

### 5.3. Dọn tài nguyên lab

```bash
kubectl delete -f scheduler-demo.yaml
kubectl label node <TEN_NODE_LAB> lab.example.com/scheduler-
```

Chỉ gỡ nhãn nếu chính bạn đã tạo nó cho bài lab. **Không thực hiện các lệnh đổi nhãn, taint hoặc cordon node trên production** khi chưa đánh giá ảnh hưởng lên workload đang chạy và các Pod mới.

## 6. Các điều kiện lập lịch thường gặp trong manifest

### Chọn nhóm node bằng nhãn và ưu tiên

`nodeSelector` phù hợp khi chỉ cần khớp nhãn chính xác. `nodeAffinity` cho phép diễn đạt “bắt buộc thuộc một trong các nhóm” và “ưu tiên nhóm này nếu có”.

```yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: kubernetes.io/arch
                operator: In
                values: ["amd64", "arm64"]
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 80
          preference:
            matchExpressions:
              - key: workload-tier
                operator: In
                values: ["general"]
```

Đoạn trên là **phần `spec` của Pod**: Pod chỉ được đặt trên node có kiến trúc thuộc danh sách, đồng thời ưu tiên node mang nhãn `workload-tier=general`. Mức `weight: 80` là trọng số *bên trong preferred node affinity*, không bảo đảm lựa chọn nếu các plugin Score khác có ảnh hưởng.

### Tránh dồn replica vào một miền lỗi

Với Deployment nhiều replica, có thể dùng `topologySpreadConstraints` để hạn chế chênh lệch số Pod giữa các zone:

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: api
```

Đây cũng là **phần `spec` của Pod**. Nó có ý nghĩa khi node được gắn nhãn topology phù hợp và selector khớp nhãn Pod của ứng dụng. `DoNotSchedule` bảo vệ ràng buộc phân bố nhưng có thể khiến replica mới chờ nếu không có vị trí hợp lệ. Nếu tính khả dụng của replica mới quan trọng hơn giới hạn skew nghiêm ngặt, xem xét `ScheduleAnyway` và thiết kế mức độ ưu tiên cho phù hợp.

### Lưu trữ và topology phải khớp nhau

Pod dùng PersistentVolume có ràng buộc node/zone có thể gặp `volume node affinity conflict`, dù CPU và memory vẫn đủ. Với StorageClass dùng `volumeBindingMode: WaitForFirstConsumer`, việc lựa chọn/binding volume được phối hợp với quyết định node để tránh cấp volume ở vị trí không phù hợp. Không nên giải quyết lỗi volume bằng cách tùy tiện gỡ node affinity hoặc đổi volume sang zone khác mà chưa hiểu dữ liệu và topology.

## 7. Điều tra Pod Pending: quy trình chẩn đoán

Bắt đầu bằng các lệnh chỉ đọc:

```bash
kubectl get pods -A -o wide
kubectl describe pod <TEN_POD> -n <NAMESPACE>
kubectl get pod <TEN_POD> -n <NAMESPACE> -o yaml
kubectl get events -n <NAMESPACE> --sort-by=.metadata.creationTimestamp
kubectl get nodes -o wide
kubectl describe node <TEN_NODE>
```

Đi theo thứ tự sau để tránh sửa nhầm tầng hệ thống:

1. **Kiểm tra `spec.nodeName`.** Nếu đã có node, đọc trạng thái container, kubelet và `Events`: `ImagePullBackOff`, mount volume lỗi hoặc container chưa khởi động có hướng xử lý khác với `FailedScheduling`.
2. **Nếu chưa có node, đọc `PodScheduled` và `Events`.** Tìm `FailedScheduling`, số node bị loại và lý do cụ thể. Kiểm tra thêm `schedulerName` và `schedulingGates` khi không thấy event như kỳ vọng.
3. **Đối chiếu yêu cầu và trạng thái node.** Xem `requests`, `Allocatable/Allocated resources`, node labels, taints, `Ready`, `Unschedulable`, volume topology và các quy tắc affinity/spread.
4. **Sửa nguyên nhân gốc.** Điều chỉnh requests theo nhu cầu thực, thêm capacity hợp lệ, sửa nhãn/affinity, bổ sung toleration *khi workload thực sự được phép chạy trên nhóm node đó*, hoặc điều chỉnh chính sách topology/volume có chủ đích.
5. **Quan sát lại việc lập lịch.** Scheduler thường tự thử lại sau cập nhật phù hợp. Xác nhận Pod được gán node, rồi tiếp tục theo dõi đến trạng thái ứng dụng mong muốn.

| Dấu hiệu trong `Events` hoặc Pod | Diễn giải thường gặp | Hướng kiểm tra đầu tiên |
| --- | --- | --- |
| `Insufficient cpu` / `Insufficient memory` | Không đủ tài nguyên theo requests trên các node khả thi | Requests của Pod, `Allocatable` và `Allocated resources` của node |
| `didn't match Pod's node affinity/selector` | Nhãn node không đáp ứng điều kiện cứng | `nodeSelector`, `nodeAffinity` và nhãn node hiện có |
| `had untolerated taint` | Node có taint mà Pod không chấp nhận | Taints, tolerations và chính sách phân vùng workload |
| `node(s) were unschedulable` | Node bị cordon hoặc bị đánh dấu không nhận Pod mới | `kubectl get nodes`, chính sách bảo trì |
| `volume node affinity conflict` | Vị trí node không tương thích volume | PV/PVC, StorageClass, zone và topology |
| `Too many pods` | Giới hạn số Pod có thể đặt trên node đã đạt ngưỡng | Pod capacity/Allocatable và số Pod trên node |
| `PodScheduled=False` với scheduling gate | Pod đang cố ý chờ điều kiện gỡ gate | `spec.schedulingGates` và thành phần quản lý gate |

Một sự kiện `0/N nodes are available` thường **không có nghĩa N node đều bị hỏng**; đó là số node scheduler đánh giá nhưng **không đủ điều kiện cho chính Pod này**. Một Pod khác có requests hoặc quy tắc khác có thể vẫn được lập lịch bình thường.

## 8. Preemption, autoscaling và những giới hạn cần nhớ

### Khi không có node hợp lệ: preemption có giúp được không?

Nếu Pod có độ ưu tiên cao hơn những Pod đang chạy, scheduler có thể cân nhắc **preemption**: yêu cầu loại bỏ một số Pod ưu tiên thấp hơn để giải phóng tài nguyên đủ cho Pod ưu tiên cao. Ưu tiên Pod thường được biểu đạt qua `PriorityClass`.

Preemption **không bảo đảm thành công**:

- Nó không làm node vi phạm những điều kiện cứng như sai nhãn bắt buộc, taint không được toleration hoặc ràng buộc volume không tương thích.
- Có thể không tồn tại tập Pod ưu tiên thấp nào đủ để nhường chỗ; việc chấm dứt Pod cũng cần thời gian.
- Scheduler cố gắng tôn trọng PodDisruptionBudget khi chọn nạn nhân, nhưng việc tuân thủ PDB trong preemption là **best-effort**, không phải bảo đảm tuyệt đối.

Trường `status.nominatedNodeName`, nếu xuất hiện, cho biết một node được *đề cử* trong quá trình xử lý; nó **chưa phải** kết quả binding cuối cùng. Cần nhìn `spec.nodeName` để xác nhận node được gán.

### Autoscaling làm gì khi scheduler không đặt được Pod?

Ba cơ chế thường được nhắc cùng nhau nhưng có nhiệm vụ khác nhau:

| Thành phần | Trách nhiệm |
| --- | --- |
| `kube-scheduler` | Chọn node và bind **Pod hiện có** vào node đủ điều kiện. |
| Horizontal Pod Autoscaler (HPA) | Điều chỉnh **số replica mong muốn** của workload theo metric/chính sách. |
| Cluster Autoscaler hoặc trình cấp phát node tương đương | Tìm cách bổ sung/giảm **năng lực node** khi workload và chính sách cho phép. |

Ví dụ HPA tăng từ 3 lên 8 replica, controller tạo thêm 5 Pod. Nếu các node hiện tại không đủ tài nguyên hoặc không thỏa topology, các Pod mới có thể chờ scheduling. Một hệ thống node autoscaling được cấu hình phù hợp có thể tạo thêm node đủ điều kiện; sau đó scheduler mới đặt các Pod đang chờ lên node. **Scheduler không trực tiếp tạo node mới.**

### Những giả định dễ sai

- **“Node còn nhiều CPU thực tế, sao Pod vẫn Pending?”** Vì quyết định dựa trên requests/Allocatable và các ràng buộc khác, không chỉ CPU đang sử dụng.
- **“Thêm toleration là Pod sẽ chạy trên node có taint?”** Chưa chắc: toleration chỉ gỡ một trở ngại, còn node selector, tài nguyên, volume và topology.
- **“Pod có nodeName rồi nghĩa là Running?”** Chưa: binding hoàn tất trước quá trình kubelet tạo container.
- **“Node mới xuất hiện thì Pod đang chạy được dời qua đó?”** Không tự động: scheduling thông thường áp dụng khi cần gán node cho Pod; di chuyển workload đòi hỏi cơ chế tạo lại/evict Pod phù hợp.
- **“Tăng priority giải quyết mọi FailedScheduling?”** Không: preemption không vượt qua các điều kiện cứng và phải có khả năng giải phóng đủ tài nguyên.

## 9. Nguyên tắc vận hành an toàn

1. **Khai báo requests có cơ sở đo đạc.** Requests quá thấp dễ tạo áp lực runtime; quá cao làm tăng Pod chờ lập lịch hoặc khiến sử dụng cluster kém hiệu quả. Phối hợp requests, limits và autoscaling theo đặc điểm workload.
2. **Dùng ràng buộc cứng cho yêu cầu thật sự bắt buộc.** Kiến trúc CPU, vị trí dữ liệu, yêu cầu bảo mật hoặc miền lỗi đôi khi là điều kiện cứng; sở thích phân bố và tối ưu chi phí thường có thể dùng ưu tiên mềm.
3. **Thiết kế taints/tolerations cùng với labels/affinity.** Taints bảo vệ nhóm node khỏi workload không phù hợp; affinity giúp workload chủ động tìm đúng nhóm node.
4. **Đảm bảo đủ capacity trong từng miền topology.** Chính sách spread hoặc anti-affinity nghiêm ngặt có thể khiến Pod mới chờ ngay cả khi cluster vẫn còn tài nguyên ở một miền khác.
5. **Điều tra bằng sự kiện và dữ liệu thực tế trước khi thay đổi cluster.** Ưu tiên lệnh đọc; kiểm soát tác động của việc uncordon, sửa taint, thay node label hay tăng priority trong môi trường chia sẻ.
6. **Xác nhận hai chặng riêng biệt:** (a) Pod đã được scheduler gán node; (b) kubelet đã chạy workload thành công. Điều này giúp phân định trách nhiệm và chọn đúng công cụ xử lý.

## Tổng kết

`kube-scheduler` biến yêu cầu khai báo của một Pod thành **quyết định chọn node**. Nó lọc bỏ các node vi phạm điều kiện cứng, chấm điểm những node còn lại theo chiến lược của cluster, rồi bind Pod để kubelet thực thi. Khả năng lập lịch phụ thuộc vào **requests, node readiness, nhãn/affinity, taints/tolerations, topology, cổng host và lưu trữ**, không thể suy ra từ một biểu đồ CPU đơn lẻ.

Khi Pod chưa chạy, câu hỏi quan trọng nhất là: **“Pod đã có `spec.nodeName` chưa?”** Nếu chưa, bắt đầu từ scheduler events và các điều kiện Filter. Nếu đã có, chuyển trọng tâm sang kubelet, image, mạng, volume và trạng thái container. Cách phân lớp này giúp triển khai, giám sát và khắc phục sự cố Kubernetes đúng nguyên tắc trạng thái mong muốn và vận hành an toàn.
