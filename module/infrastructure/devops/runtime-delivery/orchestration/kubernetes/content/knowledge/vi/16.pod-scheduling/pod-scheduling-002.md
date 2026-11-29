# NodeSelector và cách dùng label node có kiểm soát

> **Chương:** Lập lịch Pod  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Trọng tâm:** Dùng `nodeSelector` để chọn nhóm node bằng label, quản trị label node an toàn, đọc dấu hiệu `FailedScheduling` và hiểu giới hạn của ràng buộc lập lịch.

Kubernetes cố đưa **trạng thái thực tế** về **trạng thái mong muốn** cho Pod, Deployment, Service và các workload khác. Một phần thiết yếu là **scheduling**: quyết định Pod mới được đặt lên node nào. Khi một ứng dụng chỉ được phép chạy trên nhóm node có CPU architecture, hệ điều hành, phần cứng hoặc chính sách vận hành phù hợp, ta có thể gắn **label** cho node và viết **`spec.nodeSelector`** trong Pod template. Đây là cách đơn giản, dễ kiểm tra để diễn đạt một **điều kiện bắt buộc ở thời điểm lập lịch**.

Nhưng `nodeSelector` **không phải** lệnh "chạy ngay trên node này", cũng không phải cơ chế bảo mật tuyệt đối. Nó phối hợp với CPU/memory requests, taints/tolerations, node affinity, topology, volume và chính sách cluster. Thêm hoặc gỡ label là thay đổi ở **tài nguyên node cấp cluster**, có thể ảnh hưởng nhiều workload. Bài học vì vậy luôn đặt **quản lý label có kiểm soát** song song với cách viết YAML.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả vòng đời lập lịch: Pod chưa có node → scheduler lọc và xếp hạng node → Pod được gán node → kubelet khởi chạy container.
2. Giải thích label node là metadata dạng **key–value**, có phạm vi cấp cluster, và cách viết selector chỉ khớp **đồng thời** các cặp key–value.
3. Viết `nodeSelector` trong Pod và `Deployment.spec.template.spec`; sử dụng nhãn chuẩn `kubernetes.io/os`, `kubernetes.io/arch` và nhãn tùy chỉnh có prefix tổ chức.
4. Hiểu điều gì xảy ra khi **không node nào khớp**, khi node thiếu tài nguyên, khi node có taint hoặc khi Pod còn các ràng buộc khác.
5. Phân biệt `nodeSelector`, node affinity bắt buộc/ưu tiên, taints/tolerations, topology spread và `nodeName`.
6. Gắn, sửa và gỡ nhãn node theo quy trình thay đổi được phê duyệt; biết vì sao **đổi label không tự di dời Pod đang chạy**.
7. Dùng `kubectl get nodes -L`, `--show-labels`, `get pods -o wide`, `describe pod` và Events để tìm đúng nút thắt scheduling.
8. Thực hành tạo Deployment chỉ chạy trên **node lab có label riêng**, tái hiện tình huống Pod Pending, phục hồi label và kiểm tra Pod thực sự được schedule.
9. Nhận diện rủi ro gắn label sai, giả mạo label, selector quá hẹp hoặc quá rộng và tác động với autoscaling/rollout.

## 1. Pod được đặt lên node như thế nào?

Một Pod mới thông thường chưa có `spec.nodeName`. **Scheduler** quan sát Pod chưa được gán node, xem tập node và thực hiện quá trình lựa chọn. Ở mức khái niệm:

1. **Filtering:** loại các node không đáp ứng điều kiện bắt buộc như `nodeSelector`, tài nguyên có thể cấp cho requests, taints không được toleration, một số ràng buộc affinity, volume hoặc topology.
2. **Scoring:** xếp hạng các node **còn hợp lệ** theo plugin/chính sách scheduler, ví dụ phân bố tài nguyên hoặc một số ưu tiên.
3. **Binding:** gán Pod cho node đã chọn thông qua Kubernetes API.
4. **Kubelet:** trên node đó chuẩn bị container runtime, image, network, volumes và khởi chạy container; readiness/liveness và trạng thái ứng dụng được báo lại.

~~~mermaid
flowchart TD
    A["Deployment/Job/Pod tạo Pod chưa có node"] --> B["Scheduler xem Pod + Node"]
    B --> C{"Node có khớp nodeSelector?"}
    C -->|Không| D["Loại node khỏi ứng viên"]
    C -->|Có| E{"Đủ resources và các điều kiện scheduling khác?"}
    E -->|Không| D
    E -->|Có| F["Node ứng viên"]
    F --> G["Scoring / chọn node"]
    G --> H["Binding: Pod.spec.nodeName"]
    H --> I["Kubelet kéo image, mount volume, chạy container"]
    I --> J["Pod Running / Ready nếu ứng dụng khỏe"]
    D --> K{"Còn node ứng viên?"}
    K -->|Không| L["Pod Pending, Events FailedScheduling"]
~~~

**Cần phân biệt:** scheduler chọn **node**, nhưng không bảo đảm ứng dụng **Ready**. Pod có thể được gán node xong rồi gặp `ImagePullBackOff`, `FailedMount`, `CrashLoopBackOff` hoặc readiness fail; đó là các lớp sự cố khác.

### 1.1. Ba tình huống giống chữ "Pending", khác nguyên nhân

| Quan sát | Giai đoạn | Hướng điều tra |
| --- | --- | --- |
| Pod `Pending`, `NODE=<none>`, Events có `FailedScheduling` | Chưa tìm được node hợp lệ | Node labels, selector, requests, taints, affinity, PVC/topology |
| Pod `Pending` nhưng đã có `spec.nodeName` | Đã chọn node, đang chuẩn bị runtime/volume/network | `describe pod`, Events `FailedMount`, image pull, CNI, kubelet |
| Pod `Running`, `READY=0/1` | Container đã chạy nhưng chưa sẵn sàng | Readiness/startup, logs, port, dependency, ứng dụng |

Không sửa `nodeSelector` ngay chỉ vì nhìn thấy chữ `Pending`; trước tiên phải biết Pod đang kẹt **trước hay sau binding**.

### 1.2. Ai giữ trạng thái mong muốn?

Một Deployment có `replicas: 3` có thể tạo ba Pod, mỗi Pod đều mang cùng `nodeSelector` từ Pod template. ReplicaSet duy trì số Pod; scheduler cố đặt từng Pod lên các node hợp lệ. Nếu chỉ một node hợp lệ và đủ tài nguyên, **cả ba Pod có thể cùng nằm trên node đó**.

Do vậy:

- `replicas` quyết định **số Pod mong muốn**, không quyết định một Pod trên mỗi node.
- `nodeSelector` quyết định **tập node được phép lựa chọn**, không cam kết phân tán.
- `topologySpreadConstraints` hoặc affinity/anti-affinity mới giải quyết mục tiêu phân bố, theo các điều kiện và giới hạn tương ứng.
- **DaemonSet** được dùng khi mục tiêu thật là "một agent trên mỗi node phù hợp", không phải Deployment + `nodeSelector`.

## 2. Label node: metadata dùng để biểu đạt khả năng hoặc chính sách

**Node label** là cặp `key=value` gắn lên đối tượng Node trong Kubernetes API. Ví dụ:

~~~text
kubernetes.io/os=linux
kubernetes.io/arch=amd64
topology.kubernetes.io/zone=zone-a
training.example.com/pool=app-lab
~~~

Các nhãn này mang ý nghĩa khác nhau:

| Nhãn | Mục đích thường gặp | Thận trọng |
| --- | --- | --- |
| `kubernetes.io/os` | Hệ điều hành node, ví dụ `linux`/`windows` | Do hệ thống/node cung cấp; không tự sửa để "giả vờ" đổi OS |
| `kubernetes.io/arch` | Kiến trúc CPU, ví dụ `amd64`/`arm64` | Image phải hỗ trợ architecture thực; sửa nhãn sai không đổi CPU |
| `topology.kubernetes.io/zone` | Miền topology/zone | Cần dựa trên metadata đáng tin từ provider |
| `node.kubernetes.io/instance-type` | Kiểu máy của node theo provider | Chỉ phản ánh metadata có sẵn; không tự cấp máy mới |
| `node-role.kubernetes.io/control-plane` | Nhận diện vai trò trong một số cluster | Node role label có thể không có value; không nhầm label với taint |
| `training.example.com/pool` | Nhãn **tùy chỉnh** do nhóm quản lý | Chỉ gắn trên node lab được phép |

Một label **không biến đổi phần cứng**. Gắn `kubernetes.io/arch=amd64` lên node arm64 không làm image amd64 chạy được; đây là khai báo sai có thể khiến Pod bị xếp lịch tới nơi không phù hợp.

### 2.1. Cấu trúc và quy tắc đặt tên label

Label key có dạng:

~~~text
[optional-dns-prefix/]name
~~~

Trong Kubernetes:

- **Name** dài tối đa **63 ký tự**; thường gồm chữ/số, dấu `-`, `_`, `.` với ký tự đầu/cuối phù hợp quy tắc hợp lệ.
- **Prefix**, nếu dùng, là DNS subdomain dài tối đa khoảng **253 ký tự**, theo các quy tắc đặt tên DNS; nó đứng trước dấu `/`.
- **Value** dài tối đa **63 ký tự**, có thể rỗng; nếu không rỗng cần tuân quy tắc ký tự/đầu-cuối.
- Các prefix `kubernetes.io/`, `k8s.io/` và các dạng reserved liên quan dành cho các thành phần Kubernetes. **Không đặt nhãn tùy ý trong prefix dành riêng**.
- Với nhãn do nhóm tự quản lý, nên dùng **DNS domain thuộc quyền quản lý của tổ chức** hoặc prefix đã được quản trị thống nhất, chẳng hạn `scheduling.example.com/pool`.

Trong bài, `training.example.com/pool` là **tên mẫu**. Ở cluster thật, chọn prefix đã được quản trị viên phê duyệt; không nhất thiết dùng domain ví dụ này.

### 2.2. Label khác annotation, taint và node role

| Thuộc tính | Vai trò | `nodeSelector` có sử dụng trực tiếp? |
| --- | --- | --- |
| **Label** | Phân loại tài nguyên, lọc/select | **Có** |
| **Annotation** | Metadata phụ trợ thường không dùng để select | **Không** |
| **Taint** | Ngăn/giới hạn một số Pod được lập lịch hoặc tiếp tục ở node tùy effect | **Không**; đánh giá qua tolerations |
| **Node role** | Nhãn/quy ước và đôi khi đi kèm taint | Chỉ khi selector có key/value phù hợp |
| **Node condition** | `Ready`, pressure và tình trạng node | Không phải label; scheduler/kubelet có cơ chế riêng |

Ví dụ: một node có label `training.example.com/pool=app-lab` và taint `dedicated=team-a:NoSchedule`. Pod khớp `nodeSelector` nhưng **không toleration taint** vẫn có thể Pending. Label là **điều kiện cần**, không phải mọi điều kiện đủ.

### 2.3. Label nên mô tả điều gì?

Nhãn do nhóm quản lý có thể mô tả:

1. **Node pool/workload class:** `pool=api`, `pool=batch`, `pool=observability`.
2. **Phần cứng/driver được xác minh:** nhóm GPU, accelerator hoặc ổ đĩa đặc thù.
3. **Yêu cầu vận hành:** node đã qua xác nhận compliance hoặc có cơ chế runtime phù hợp.
4. **Phân loại môi trường có chính sách rõ:** lab, staging, production trong phạm vi cluster tương ứng.

Không nên nhúng **mật khẩu, token, thông tin cá nhân, tên khách hàng nhạy cảm** vào label. Node labels thường bị đọc rộng rãi qua API, audit, dashboard và `kubectl describe node`.

### 2.4. Cách xem label node an toàn

~~~bash
# Node là tài nguyên cluster-scoped, không có -n namespace.
kubectl config current-context
kubectl get nodes -o wide

# Xem toàn bộ label (dài; không cần gửi nguyên output nếu có metadata hạn chế).
kubectl get nodes --show-labels

# Xem riêng vài label theo cột.
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch,training.example.com/pool

# Lọc các node có đúng label/value.
kubectl get nodes -l training.example.com/pool=app-lab -o wide

# Lọc các node có key (bất kỳ value).
kubectl get nodes -l 'training.example.com/pool' -o wide
~~~

Ký tự quote trong ví dụ theo **Bash/POSIX shell**; PowerShell có cách quote tương thích ở nhiều trường hợp nhưng quy tắc xuống dòng và biến shell có thể khác.

**Đừng dựa vào cột STATUS=Ready để suy luận node có nhãn đúng**. Đó là hai tín hiệu riêng.

## 3. `nodeSelector`: yêu cầu bắt buộc dựa trên cặp key–value

`nodeSelector` là một map nằm tại `Pod.spec.nodeSelector`. Mỗi entry yêu cầu node có **đúng key và value** tương ứng.

### 3.1. Một điều kiện đơn giản

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: selector-one-pod
  namespace: sched-lab
spec:
  nodeSelector:
    training.example.com/pool: app-lab
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["echo running; exec sleep 3600"]
~~~

Pod này chỉ là **ví dụ minh họa**, không yêu cầu chạy ở production. Scheduler chỉ được cân nhắc các node có:

~~~text
training.example.com/pool=app-lab
~~~

Nếu cluster không có node nào mang nhãn đó, Pod có thể **Pending** và có Event `FailedScheduling`. Kubernetes **không tự gắn nhãn node** hoặc tạo node mới theo ý muốn của Pod.

### 3.2. Nhiều điều kiện = phép AND

~~~yaml
nodeSelector:
  kubernetes.io/os: linux
  kubernetes.io/arch: amd64
  training.example.com/pool: app-lab
~~~

Node phải thỏa **đồng thời tất cả**:

~~~text
OS = linux
AND architecture = amd64
AND pool = app-lab
~~~

| Node | `os` | `arch` | `pool` | Khớp selector? |
| --- | --- | --- | --- | --- |
| node-a | linux | amd64 | app-lab | **Có** |
| node-b | linux | arm64 | app-lab | Không |
| node-c | windows | amd64 | app-lab | Không |
| node-d | linux | amd64 | batch | Không |
| node-e | linux | amd64 | *(thiếu key)* | Không |

Không có phép OR trong map `nodeSelector`. Nếu yêu cầu "pool=a **hoặc** pool=b", cần thiết kế node affinity với `In` hoặc nhiều `nodeSelectorTerms` phù hợp; tránh viết hai lần cùng key trong YAML vì key bị trùng là không hợp lệ/khó dự đoán theo công cụ parse.

### 3.3. Selector khớp label không có nghĩa Pod chắc chắn chạy được

Một node được chọn qua label vẫn có thể bị loại vì:

- Thiếu CPU/memory **allocatable còn khả dụng cho requests**.
- Taint `NoSchedule` hoặc `NoExecute` không được toleration.
- Điều kiện node/`Unschedulable`.
- Ràng buộc `nodeAffinity`, `podAffinity`/`podAntiAffinity` hoặc topology spread.
- PV/PVC với zone/node affinity không khớp node.
- Giới hạn host port, volume hoặc chính sách admission/scheduler.

Vì vậy, khi có `FailedScheduling`, đọc **toàn bộ message** của scheduler; không gắn thêm nhãn để "chữa" thiếu CPU hoặc volume.

### 3.4. Đặt `nodeSelector` ở đâu trong controller?

Với Deployment, trường nằm trong **`spec.template.spec`**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: sched-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      nodeSelector:
        training.example.com/pool: app-lab
      containers:
        - name: app
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args: ["echo started; exec sleep 3600"]
~~~

Phân biệt hai selector dễ nhầm:

| Trường | Đối tượng được chọn | Ví dụ |
| --- | --- | --- |
| `Deployment.spec.selector.matchLabels` | **Pod** mà Deployment/ReplicaSet quản lý | `app: catalog-api` |
| `Deployment.spec.template.spec.nodeSelector` | **Node** scheduler được phép chọn cho Pod mới | `training.example.com/pool: app-lab` |
| `Service.spec.selector` | **Pod** làm backend Service | `app: catalog-api` |

**Node label không phải Pod label.** Gắn `app=catalog-api` lên Node không giúp `Deployment.spec.selector` nhận diện Pod. Ngược lại, gắn `training.example.com/pool=app-lab` lên Pod không làm node khớp `nodeSelector`.

### 3.5. Những nơi khác có Pod template

`nodeSelector` cũng có thể được đặt trong:

- `StatefulSet.spec.template.spec.nodeSelector`;
- `DaemonSet.spec.template.spec.nodeSelector`;
- `Job.spec.template.spec.nodeSelector`;
- Pod được tạo trực tiếp ở `Pod.spec.nodeSelector`.

Với DaemonSet, chọn node là một phần cốt lõi của mô hình "một Pod trên mỗi node phù hợp"; cần xét thêm tolerations đặc biệt của DaemonSet và lịch cập nhật node pool. Với StatefulSet và PVC, hãy cân nhắc **zone/node affinity của volume**, không ép Pod sang node khác zone chỉ vì label.

## 4. Cách quản trị node label có kiểm soát

Thêm label node là thao tác **ghi vào tài nguyên cấp cluster**. Người được phép thao tác cần hiểu blast radius: thay label có thể làm **Pod mới của nhiều Deployment/Job/DaemonSet** được phép hoặc không được phép schedule. Trên cluster shared hoặc production, thao tác phải đi qua runbook/change review hoặc hệ thống quản lý node pool của tổ chức.

### 4.1. Quy tắc quản trị nhãn

1. **Chủ sở hữu rõ ràng:** platform team, infra-as-code hay node autoscaler/provider? Ai được ghi và ai phải được thông báo?
2. **Tên được chuẩn hóa:** ví dụ `training.example.com/pool` thay vì tạo nhiều nhãn gần giống nhau như `pool`, `nodePool`, `node-pool`.
3. **Giá trị ít và ổn định:** `app-lab`, `batch`, `observability`; tránh tạo label mới theo từng deploy nếu không cần.
4. **Không ghi đè nhãn hệ thống/provider:** những nhãn `kubernetes.io/*`, topology và metadata instance type không phải nơi diễn đạt sở thích của ứng dụng.
5. **Xác minh trước khi sửa:** đọc nhãn hiện tại, owner, workloads liên quan và số Pod dùng selector đó.
6. **Có kế hoạch rollback:** nếu key chưa từng có trên node lab, có thể gỡ đúng key; nếu key đã có, phải biết **giá trị gốc** và quy trình restore.
7. **Không đưa Secret vào label:** labels thường được export rộng.
8. **Không dùng node label làm ranh giới an ninh duy nhất:** cần RBAC, admission, taints/tolerations, identity và policy tương ứng.

### 4.2. Đọc trạng thái node trước khi thay đổi

~~~bash
# Chỉ quan sát.
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -L training.example.com/pool

# Thay LAB_NODE bằng tên node lab thực được cho phép chỉnh sửa.
LAB_NODE="worker-lab-1"
kubectl get node "$LAB_NODE" --show-labels
kubectl describe node "$LAB_NODE"
~~~

Với từng node chuẩn bị thay:

- Xác nhận **node thuộc cluster lab đúng context**, không phải node hệ thống/production.
- Xem label `training.example.com/pool` đã tồn tại chưa.
- Xem taints/conditions và Pod đang chạy trên node nếu có quyền quan sát.
- Xác minh bạn có quyền API:

~~~bash
kubectl auth can-i get nodes
kubectl auth can-i patch nodes
kubectl auth can-i update nodes
~~~

Node là **cluster-scoped**: không dùng `--namespace` như quyền giới hạn theo namespace. Có quyền sửa node là quyền mạnh, nên người học không nhất thiết được cấp; nếu không có, **chuyển sang bài thực hành chỉ đọc**.

### 4.3. Gắn label trên đúng node được sở hữu

~~~bash
# CHỈ trên node lab không có nhãn này từ trước và được phép thay metadata.
kubectl label node "$LAB_NODE" training.example.com/pool=app-lab

# Xác minh nhãn đã vào Node API.
kubectl get node "$LAB_NODE" -L training.example.com/pool
kubectl get nodes -l training.example.com/pool=app-lab -o wide
~~~

Nếu key đã tồn tại với giá trị khác, lệnh `kubectl label` có thể từ chối ghi đè. **Đừng thêm `--overwrite` cho tiện** khi chưa biết nhãn gốc có đang được Deployment/DaemonSet/automation khác dùng không.

### 4.4. Thay giá trị và gỡ label

Chỉ khi **cùng chủ sở hữu đã phê duyệt** việc thay đổi:

~~~bash
# Minh họa thay đổi có chủ đích; KHÔNG phải bước mặc định của lab.
# kubectl label node "$LAB_NODE" training.example.com/pool=app-lab --overwrite

# Gỡ nhãn được chính bạn tạo nếu key này không còn được workload dùng.
kubectl label node "$LAB_NODE" training.example.com/pool-
~~~

Cú pháp hậu tố `-` trong lệnh thứ hai có nghĩa **xóa key label**, không đặt value là dấu trừ. Nếu nhãn tồn tại từ trước, **không gỡ**; phải khôi phục đúng giá trị gốc theo runbook hoặc để hệ thống quản lý node pool reconcile.

### 4.5. Vì sao không nên chỉnh nhãn thủ công trên node do autoscaler/provider quản lý?

Với managed Kubernetes/Cluster Autoscaler/Karpenter hoặc cơ chế node provisioning khác, nhiều node là **ephemeral**. Nhãn gắn thủ công vào một node đang sống có thể:

- Mất khi node bị thay.
- Không được kế thừa bởi node mới sau scale-out.
- Bị controller/provisioner hoàn tác.
- Không giúp autoscaler quyết định thêm node thuộc nhóm đúng.

Đối với node pool production, định nghĩa label ở **node group template, machine template, NodePool hoặc IaC nguồn sự thật** phù hợp với provider. Trước khi rollout, kiểm tra nhãn được áp dụng **cho cả node hiện tại lẫn node được tạo về sau**.

### 4.6. Nhãn phục vụ bảo mật cần nguồn đáng tin cậy

Một số workload chỉ được chạy trên node đã xác thực compliance, ví dụ FIPS hoặc PCI. Chỉ dựa vào label tùy chỉnh do mọi actor có quyền sửa node đặt có thể bị **giả mạo**.

Kubernetes hỗ trợ mô hình **Node authorizer + NodeRestriction admission plugin** nhằm giới hạn một số hành động/label mà kubelet có thể tự thay. Khi tính năng được cấu hình đúng, nhóm có thể dùng **prefix label được bảo vệ theo quy ước `node-restriction.kubernetes.io`** cho các yêu cầu isolation, ví dụ nhãn có DNS prefix chứa `node-restriction.kubernetes.io` do platform team kiểm soát.

**Không mặc định cluster đã bật NodeRestriction hoặc mọi label có prefix trông giống tên này đều đáng tin.** Cần xác nhận cấu hình thực, quyền quản trị node, admission và nguồn cấp nhãn. Labels giúp scheduling, nhưng không thay thế sandboxing, image policy, RBAC, NetworkPolicy và kiểm soát truy cập dữ liệu.

## 5. Đổi label node không tự di chuyển Pod đang chạy

Đây là ranh giới rất dễ bị hiểu sai. `nodeSelector` là **ràng buộc khi scheduler lựa chọn node cho Pod**; thay đổi nhãn node sau khi Pod đã được gán node **không tự kích hoạt eviction hoặc reschedule Pod đang chạy**.

### 5.1. Ví dụ theo dòng thời gian

~~~text
09:00 worker-a có label training.example.com/pool=app-lab
09:01 Pod api-1 cần pool=app-lab → scheduler gán worker-a
09:02 Pod api-1 Running và Ready

09:10 quản trị viên gỡ label pool=app-lab khỏi worker-a
09:11 Pod api-1 có thể vẫn Running trên worker-a

09:12 Deployment tạo thêm Pod api-2 cần pool=app-lab
09:13 nếu không còn node khác khớp → api-2 Pending/FailedScheduling
~~~

Đây là hành vi mong đợi của **scheduling constraint**. Kubernetes không chủ động di chuyển tiến trình đang sống như máy ảo chỉ vì điều kiện node không còn đúng.

### 5.2. Điều gì khiến Pod được chọn node lại?

Pod mới hoặc Pod thay thế cần đi qua scheduler khi:

- Controller tạo replica mới.
- Pod cũ bị xóa/evicted và ReplicaSet/StatefulSet/Job tạo Pod mới theo semantics của controller.
- Deployment Pod template thay đổi, tạo rollout với Pod mới.
- Node lỗi và controller sau quá trình phát hiện/thu hồi tạo Pod thay thế nếu cần.

Không có thao tác chung "tái schedule Pod hiện tại sang node khác" mà vẫn giữ nguyên Pod UID, network/socket và bộ nhớ. Thường Kubernetes **tạo đối tượng Pod mới**, và dữ liệu tạm/địa chỉ cũ không được bảo đảm giữ.

### 5.3. Đổi `nodeSelector` trong Deployment có tác động khác đổi label Node

| Thao tác | Tác động thường gặp |
| --- | --- |
| **Đổi label Node** | Thay tập node hợp lệ cho **Pod mới**; Pod đã chạy thường không tự bị di dời |
| **Đổi `Deployment.spec.template.spec.nodeSelector`** | Thay **Pod template** → có thể tạo ReplicaSet/revision mới và rollout các Pod theo constraint mới |
| **Scale Deployment từ 2 lên 3** | Pod thêm được tạo với selector hiện tại; thường không tạo template revision chỉ vì scale |
| **Gỡ nodeSelector khỏi Deployment template** | Pod mới có phạm vi scheduling rộng hơn, nhưng vẫn chịu các ràng buộc khác |
| **Đặt `spec.nodeName` trong Pod** | Chỉ đích danh node và bỏ qua bước chọn node thông thường của scheduler; không phải thay thế an toàn cho selector |

**Không sửa `nodeSelector` trực tiếp trên Pod đã được gán node rồi trông chờ nó di chuyển**. Phần lớn các trường của Pod spec không thể cập nhật tự do sau khi tạo. Với workload controller, phải sửa **Pod template trong nguồn quản lý** và rollout đúng cách.

### 5.4. Có thể dùng taint để "đuổi" Pod không?

Taint `NoSchedule` chủ yếu ngăn **Pod mới** không toleration vào node; nó không tự đuổi mọi Pod đã chạy. Taint `NoExecute` có thể khiến Pod không toleration bị **evict** theo semantics tương ứng.

**Cảnh báo:** gắn `NoExecute` là một thao tác mạnh có thể ảnh hưởng mọi workload trên node. Không dùng nó làm cách thử nodeSelector trong cluster chia sẻ hoặc production. Sự khác biệt giữa sửa nhãn và eviction phải được hiểu và đánh giá tác động riêng.

## 6. So sánh nodeSelector với các cơ chế scheduling liên quan

### 6.1. Node affinity: biểu thức linh hoạt hơn

`nodeSelector` hỗ trợ các phép **đúng key–value** kết hợp AND. Node affinity có thể hỗ trợ:

- `requiredDuringSchedulingIgnoredDuringExecution`: điều kiện **bắt buộc** khi scheduling, ví dụ `In`, `NotIn`, `Exists`, `DoesNotExist`, `Gt`, `Lt`.
- `preferredDuringSchedulingIgnoredDuringExecution`: **ưu tiên mềm**; scheduler cố chọn node thỏa khi có thể, nhưng vẫn có thể chọn node khác.

Ví dụ chọn pool `app-lab` **hoặc** `batch-lab`:

~~~yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: training.example.com/pool
              operator: In
              values:
                - app-lab
                - batch-lab
~~~

Biểu thức này linh hoạt hơn map `nodeSelector`. Với `nodeSelectorTerms`, những term độc lập được OR, còn nhiều yêu cầu trong cùng một term được AND theo semantics affinity.

Ví dụ **ưu tiên** một zone khi có thể:

~~~yaml
affinity:
  nodeAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        preference:
          matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values: [zone-a]
~~~

Ưu tiên không phải yêu cầu bắt buộc; nếu node `zone-a` không hợp lệ vì các ràng buộc cứng khác, scheduler có thể chọn zone khác.

### 6.2. `nodeSelector` và node affinity cùng tồn tại

~~~yaml
nodeSelector:
  kubernetes.io/os: linux
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: training.example.com/pool
              operator: In
              values: [app-lab, batch-lab]
~~~

Các điều kiện được kết hợp: node phải là `linux` **và** pool thuộc `app-lab` hoặc `batch-lab`. Không có chuyện node affinity tự động override nodeSelector.

Một số cluster còn có **scheduler profile `addedAffinity`**, admission policy hoặc defaulting cơ chế riêng. Nếu Pod dường như thỏa selector nhưng vẫn Pending, cần xem toàn bộ policy và Events; những ràng buộc ngầm theo profile có thể ảnh hưởng kết quả.

### 6.3. Taints/tolerations: cơ chế bổ sung, không thay thế selector

Giả sử một node pool được dành cho ứng dụng phân tích:

~~~text
Node label:
  scheduling.example.com/pool=analytics

Node taint:
  dedicated=analytics:NoSchedule
~~~

Pod phù hợp có thể khai báo:

~~~yaml
nodeSelector:
  scheduling.example.com/pool: analytics
tolerations:
  - key: dedicated
    operator: Equal
    value: analytics
    effect: NoSchedule
~~~

- `nodeSelector` **kéo** Pod vào phạm vi những node mang nhãn.
- Taint `NoSchedule` **đẩy ra** các Pod không có toleration phù hợp.
- Toleration chỉ **cho phép** đi qua rào taint, **không ép** Pod chọn node đó.

**Dùng cả hai khi muốn pool dedicated có kiểm soát**. Nhưng đây vẫn là scheduling policy, chưa phải security isolation hoàn chỉnh; cần admission/RBAC và các control khác để ngăn workload không đáng tin tự thêm toleration hoặc đổi selector.

### 6.4. Pod affinity và topology spread

| Cơ chế | Hỏi câu gì? | Ví dụ |
| --- | --- | --- |
| **nodeSelector** | Node có đúng label này không? | Chỉ Linux node pool app |
| **required nodeAffinity** | Node có thỏa biểu thức hard constraint không? | Pool thuộc `In(app,batch)` |
| **preferred nodeAffinity** | Nên ưu tiên node nào? | Ưu tiên zone-a |
| **podAffinity** | Nên/phải đặt gần Pod có nhãn nào? | Gần cache tier khi phù hợp |
| **podAntiAffinity** | Tránh đặt cùng domain với Pod có nhãn nào? | Tránh hai replica cùng node |
| **topologySpreadConstraints** | Phân bố replica giữa node/zone có cân bằng không? | Giữ số replica tương đối đều theo zone |
| **taints/tolerations** | Pod có được phép vượt hạn chế đặt trên node không? | Dedicated GPU pool |
| **`spec.nodeName`** | Bind trực tiếp vào node cụ thể? | Thao tác đặc biệt, thường không nên cho workload quản lý |

Với Deployment `replicas: 3` và nodeSelector chọn hai node, **có thể cả ba Pod vào một node** nếu policy không yêu cầu phân bố. Nếu SLO yêu cầu chịu lỗi node, cân nhắc topology spread hoặc anti-affinity; cần kiểm tra cluster đủ node/zone để không làm Pod Pending vì ràng buộc quá chặt.

### 6.5. `nodeName` có khác gì `nodeSelector`?

`spec.nodeName` là tên **một node cụ thể** được gán cho Pod. Nếu đặt trực tiếp, Pod có thể bỏ qua bước lựa chọn node thông thường của scheduler; các ràng buộc scheduling như `nodeSelector` và taint `NoSchedule` có thể **không được scheduler đánh giá theo cách thông thường**.

Điều đó **không làm đảm bảo Pod chạy**: kubelet vẫn cần node tồn tại/khỏe, image/volume/CNI và các điều kiện runtime khác. Với workloads cần tự phục hồi và autoscaling, **không hard-code `nodeName`**. Dùng nodeSelector hoặc node affinity để mô tả ý định, để scheduler và controller xử lý node biến động.

## 7. Tương tác với tài nguyên, volume, autoscaling và rollout

### 7.1. Node hợp nhãn nhưng không đủ CPU/memory

Scheduler xét **resource requests** của các container, kết hợp Pod overhead/Pod-level semantics phù hợp và tình trạng allocatable đã được phân bổ, không chỉ CPU thực đang nhàn rỗi.

~~~yaml
resources:
  requests:
    cpu: 500m
    memory: 512Mi
  limits:
    cpu: "1"
    memory: 1Gi
~~~

Nếu node pool app-lab còn rất ít allocatable cho requests, Pod có thể Pending với `Insufficient cpu` hoặc `Insufficient memory` dù label khớp. **Thay label không tạo thêm capacity**. Cân nhắc tối ưu requests, thêm node phù hợp hoặc chỉnh cấu hình node pool/Cluster Autoscaler theo quyền.

### 7.2. Volume cũng có topology

Với Pod dùng PVC:

- PV có thể có node affinity/zone constraints.
- StorageClass `WaitForFirstConsumer` có thể phối hợp provisioning với scheduling.
- Local PV hoặc cloud block storage có thể chỉ gắn trên node/zone nhất định.

Một `nodeSelector` buộc Pod vào zone-b trong khi PV chỉ phù hợp zone-a có thể khiến Pod Pending hoặc mount thất bại. Khi xem Events, cần đối chiếu **nodeSelector + PVC/PV topology**, không "sửa" bằng cách xóa PVC đang chứa dữ liệu.

### 7.3. Cluster Autoscaler có tự thêm node đúng label không?

Không nên giả định. Autoscaler/provisioner thường dựa vào **node group template, labels, taints, capacity và cấu hình riêng** để quyết định có thể tạo node đáp ứng Pod Pending hay không.

Nếu người vận hành chỉ **gắn thủ công label** lên một node hiện có, node group template có thể **không mang nhãn đó**; khi cần scale-out, autoscaler có thể không biết cách tạo thêm node phù hợp. Một Pod Pending với nodeSelector quá hẹp có thể nằm Pending lâu dù cluster đang bật autoscaling.

Vì vậy các label quan trọng phải được quản lý ở **nguồn định nghĩa node pool** và được kiểm tra trong kịch bản node mới tham gia.

### 7.4. HPA không làm selector biến mất

Horizontal Pod Autoscaler tăng số replica của Deployment nhưng **Pod mới vẫn mang nodeSelector hiện hành**. Nếu từ 2 lên 10 replica trong khi node pool chỉ có capacity cho 4, sáu Pod còn lại có thể Pending.

Phối hợp HPA với Cluster Autoscaler hoặc node provisioning:

1. Xác định node pool có thể mở rộng theo nhãn.
2. Đặt requests phản ánh tải thực, giới hạn tài nguyên phù hợp.
3. Dự phòng capacity cho rollout surge.
4. Theo dõi Pod Pending, scheduled/unscheduled, node pool scale-up failures và SLO.

### 7.5. Đổi Pod template là một rollout

Trong Deployment, sửa `spec.template.spec.nodeSelector` thay đổi **Pod template**. Deployment controller có thể tạo ReplicaSet mới và bắt đầu RollingUpdate:

~~~text
Deployment v1: selector pool=old
     ↓
Thay Pod template: selector pool=app-lab
     ↓
ReplicaSet v2 tạo Pod mới
     ↓
Scheduler chỉ chọn node pool=app-lab
     ↓
Pod v2 Ready/Available → controller giảm Pod v1 theo strategy
~~~

Nếu không có node/capacity ở pool mới, rollout có thể kẹt. Với `maxUnavailable: 0`, controller thường cố giữ replica cũ Available trong quá trình cập nhật, nhưng **không bảo đảm tuyệt đối không downtime** trước các sự cố node/ứng dụng độc lập. Cần theo dõi `rollout status` và Deployment conditions.

### 7.6. Dự phòng thay node

Một node đang chạy Pod có thể bị nâng cấp, drain hoặc lỗi. Nếu cluster chỉ có một node khớp `nodeSelector`, Pod thay thế có thể không chạy ở đâu khác. Để tránh single point of failure:

- Có đủ node đáp ứng selector ở các failure domains.
- Áp dụng topology spread/anti-affinity khi phù hợp.
- Quản lý labels trên node mới, không chỉ node hiện hữu.
- Có PodDisruptionBudget phù hợp với voluntary disruptions, **không nhầm PDB với cơ chế pin node**.
- Kiểm thử failover và capacity trong maintenance window.

## 8. Bài lab có kiểm soát: chọn node bằng label, quan sát Pending và phục hồi

**Phạm vi:** chỉ trên **cluster lab** và **node lab do bạn có quyền quản lý**. Bài này cố tình tạo Pod Pending trước khi node được gắn nhãn, nhưng **không cordon, drain, taint hoặc xóa node**, không tác động đến daemon hệ thống.

### 8.1. Chuẩn bị và kiểm tra rủi ro

Giả sử:

- Namespace dành riêng cho bài là `sched-lab`; nếu namespace đã tồn tại và có tài nguyên của người khác, hãy dùng namespace khác được cấp phép và cập nhật manifest.
- Chỉ một Node được cấp phép chỉnh nhãn, tên minh họa là `worker-lab-1`; bạn phải thay bằng **tên node thực tế**.
- Label dùng riêng cho lab là `training.example.com/pool=app-lab`.
- Cluster có image `busybox:1.36` từ registry được phép, có khả năng chạy container non-root và cấp CPU/RAM nhỏ.
- Không có Deployment `selector-demo` hoặc node label đó đã được người khác sử dụng; nếu có, **không ghi đè**.

Các thao tác **chỉ đọc** trước khi tạo:

~~~bash
kubectl config get-contexts
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get nodes -L training.example.com/pool
kubectl get nodes -l training.example.com/pool=app-lab

# Thay bằng một node riêng của lab.
LAB_NODE="worker-lab-1"
kubectl get node "$LAB_NODE" --show-labels
kubectl describe node "$LAB_NODE"

kubectl auth can-i create deployments -n sched-lab
kubectl auth can-i patch nodes
~~~

Nếu bạn **không có quyền cập nhật node** hoặc cluster không có node lab riêng, **không xin cấp quyền rộng chỉ để làm bài**. Chuyển sang bài tập chỉ đọc ở Mục 9 và phân tích Events của một Pod test đã có.

**Đối với node có key `training.example.com/pool` sẵn**, hãy dừng phần thay đổi label và chọn node lab khác hoặc thống nhất phương án với owner. Không dùng `--overwrite` khi chưa hiểu tác động.

### 8.2. Manifest đầy đủ: Deployment hai Pod yêu cầu cùng node pool

Lưu thành `selector-demo.yaml` trên máy của bạn:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: selector-demo
  namespace: sched-lab
  labels:
    app: selector-demo
spec:
  replicas: 2
  revisionHistoryLimit: 2
  selector:
    matchLabels:
      app: selector-demo
  template:
    metadata:
      labels:
        app: selector-demo
    spec:
      automountServiceAccountToken: false
      nodeSelector:
        training.example.com/pool: app-lab
      terminationGracePeriodSeconds: 20
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: observer
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Starting pod=$POD_NAME on node=$NODE_NAME"
              touch /work/ready
              while true; do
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
          volumeMounts:
            - name: work
              mountPath: /work
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -f /work/ready"]
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: work
          emptyDir: {}
~~~

**Manifest minh họa vận hành an toàn:** không `privileged`, không `hostNetwork`/`hostPath`, không mount token ServiceAccount. `emptyDir` chỉ dùng làm nơi tạo file readiness không quan trọng. Dùng Downward API lấy `POD_NAME` và `NODE_NAME` để quan sát node được scheduler chọn, **không cần truy vấn Kubernetes API từ container**.

### 8.3. Tại sao các trường trong manifest quan trọng?

| Trường | Mục tiêu |
| --- | --- |
| `spec.replicas: 2` | Tạo hai Pod để thấy rằng nodeSelector **không bắt buộc một Pod mỗi node** |
| `selector.matchLabels: app=selector-demo` | Deployment chọn Pod; **không phải chọn Node** |
| `template.spec.nodeSelector` | Scheduler chỉ xem node có `training.example.com/pool=app-lab` |
| `automountServiceAccountToken: false` | Lab không cần token API trong container |
| `fieldRef.spec.nodeName` | In tên node nơi container đang chạy, không ghi cứng node |
| `resources.requests` | Scheduler kiểm tra tài nguyên trước binding |
| `readinessProbe` | Quan sát sự khác biệt giữa có Pod và Pod Ready |
| `emptyDir` | Không phụ thuộc PVC/CSI để tập trung vào scheduling |
| `runAsNonRoot` + `capabilities.drop` | Giảm quyền container theo yêu cầu lab |

Trong cluster có Pod Security/registry policies khác nhau, image hoặc security context có thể cần điều chỉnh theo quy định. **Không tắt admission bảo mật hoặc sửa cấu hình hệ thống** chỉ để chạy ví dụ.

### 8.4. Bước A — Tạo Deployment khi chưa có node khớp

Nếu chắc chắn **không node nào** có label `training.example.com/pool=app-lab`:

~~~bash
# Chỉ tạo namespace lab khi chưa tồn tại và bạn có quyền.
kubectl create namespace sched-lab

# Tạo Deployment từ manifest riêng, không sửa node ở bước này.
kubectl apply -f selector-demo.yaml

kubectl -n sched-lab get deployment selector-demo
kubectl -n sched-lab get pods -l app=selector-demo -o wide
kubectl -n sched-lab get events --sort-by=.metadata.creationTimestamp
~~~

Để xem một Pod cụ thể:

~~~bash
# Chọn TEN_POD từ kết quả get thực tế.
kubectl -n sched-lab describe pod TEN_POD
kubectl -n sched-lab get pod TEN_POD -o yaml
~~~

**Kết quả kỳ vọng trong tình huống không node khớp:**

~~~text
POD           READY   STATUS    NODE
selector-...  0/1     Pending   <none>

PodScheduled=False
Reason=Unschedulable
Event=FailedScheduling
... node(s) didn't match Pod's node affinity/selector
~~~

Đây là **đầu ra minh họa**, không phải số lượng node/Events cố định. Scheduler có thể báo nhiều lý do song song; nếu không có node nào khớp selector và vẫn còn ràng buộc tài nguyên/taint, message có thể liệt kê nhiều nhóm node.

Nếu Pod đã Running dù chưa chủ động label node, hãy kiểm tra có node nào **đã mang nhãn sẵn** hoặc Pod template hiện tại khác với manifest bạn tưởng. Không gỡ label của node không thuộc sở hữu chỉ để ép Pending.

### 8.5. Bước B — Gắn nhãn đúng node lab và chờ scheduler hội tụ

Chỉ sau khi xác minh `LAB_NODE` là node riêng được phép sửa:

~~~bash
LAB_NODE="worker-lab-1"

# Đọc lại nhãn trước khi sửa.
kubectl get node "$LAB_NODE" -L training.example.com/pool

# THAO TÁC GHI: gắn nhãn duy nhất trên node lab.
kubectl label node "$LAB_NODE" training.example.com/pool=app-lab

# Xác minh tập node bắt đầu khớp.
kubectl get nodes -l training.example.com/pool=app-lab -o wide

# Quan sát Pod được chọn node; Ctrl+C để dừng watch.
kubectl -n sched-lab get pods -l app=selector-demo -o wide -w
~~~

Khi scheduler xử lý lại Pod, Pod có thể được gán vào node mang label nếu không còn ràng buộc khác cản trở. Sau khi container khởi động và readiness thành công:

~~~bash
kubectl -n sched-lab rollout status deployment/selector-demo --timeout=180s
kubectl -n sched-lab get deployment selector-demo
kubectl -n sched-lab get pods -l app=selector-demo -o wide
kubectl -n sched-lab logs deployment/selector-demo -c observer --tail=10
~~~

Đầu ra log minh họa:

~~~text
Starting pod=selector-demo-... on node=worker-lab-1
~~~

**Điểm quan sát:** cả hai Pod **có thể cùng chạy trên một node** nếu node đó có đủ capacity và không có anti-affinity/topology spread cứng. `nodeSelector` xác định **pool được phép**, không phân bố replica.

### 8.6. Bước C — So sánh Pod spec với Node labels

~~~bash
# Thấy node được chọn thực tế.
kubectl -n sched-lab get pods -l app=selector-demo \
  -o custom-columns=POD:.metadata.name,NODE:.spec.nodeName,PHASE:.status.phase

# Thấy nodeSelector mà Deployment đang yêu cầu.
kubectl -n sched-lab get deployment selector-demo \
  -o jsonpath='{.spec.template.spec.nodeSelector}'

# Thấy nhãn Node.
kubectl get node "$LAB_NODE" -L training.example.com/pool
~~~

Phải đối chiếu **ba thứ khác nhau**: `template.spec.nodeSelector`, `metadata.labels` của Node và `spec.nodeName` của Pod đã được gán.

### 8.7. Bước D — Tùy chọn: chứng minh gỡ nhãn không đuổi Pod đang chạy

**Chỉ trên node lab và khi bạn là chủ sở hữu label**, không làm trên node shared hoặc nơi có agent sản xuất. Bước này đổi node label trong thời gian ngắn; phải có kế hoạch khôi phục trước.

~~~bash
# Gỡ label LAB do bạn vừa tạo.
kubectl label node "$LAB_NODE" training.example.com/pool-

# Pod cũ có thể vẫn Running/Ready trên node này.
kubectl -n sched-lab get pods -l app=selector-demo -o wide

# Tạo thêm một Pod cần nodeSelector hiện tại.
kubectl -n sched-lab scale deployment/selector-demo --replicas=3
kubectl -n sched-lab get pods -l app=selector-demo -o wide
~~~

Nếu trong cluster không có node nào khác mang label, Pod mới thường **Pending**, trong khi các Pod cũ vẫn có thể **Running** trên node đã mất label. Nếu Pod mới đã chạy ở node khác, điều đó có thể hoàn toàn đúng vì node khác vẫn khớp.

**Phục hồi ngay phạm vi lab:**

~~~bash
# Trả lại nhãn ban đầu do bạn tạo.
kubectl label node "$LAB_NODE" training.example.com/pool=app-lab

# Quan sát hội tụ, sau đó trả số replica về 2.
kubectl -n sched-lab rollout status deployment/selector-demo --timeout=180s
kubectl -n sched-lab scale deployment/selector-demo --replicas=2
kubectl -n sched-lab get pods -l app=selector-demo -o wide
~~~

Đối với **label vốn tồn tại từ trước**, bạn không được tự gỡ rồi gắn lại như trên; trong trường hợp đó **bỏ qua bước tùy chọn**.

### 8.8. Bước E — Dọn đúng tài nguyên đã tạo

~~~bash
# Xóa Deployment thuộc bài lab; chỉ khi đã xác minh đúng context/namespace.
kubectl -n sched-lab delete deployment selector-demo --ignore-not-found

# Kiểm tra Pod lab đã được thu hồi.
kubectl -n sched-lab get pods -l app=selector-demo

# Nếu bạn đã tạo nhãn trên node lab và không có workload khác dùng nhãn:
kubectl label node "$LAB_NODE" training.example.com/pool-

# Xác minh nhãn không còn trên node này.
kubectl get node "$LAB_NODE" -L training.example.com/pool
~~~

Namespace `sched-lab` chỉ nên được xóa nếu **bạn tạo riêng và đã kiểm kê không còn tài nguyên của người khác**. Không dùng `kubectl delete pods --all -A`, không gỡ các nhãn do cloud provider/platform team đặt và không gắn nhãn control-plane node để "hoàn thành" số Pod mong muốn.

### 8.9. Biến thể chỉ đọc khi không có quyền sửa node

Bạn vẫn có thể học và báo cáo mà không thay Node/Pod:

~~~bash
kubectl config current-context
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch
kubectl get nodes --show-labels

# Thay NS/WORKLOAD bằng namespace/Deployment đã được cho phép xem.
kubectl -n NS get deployment WORKLOAD -o yaml
kubectl -n NS get pods -o wide
kubectl -n NS get events --sort-by=.metadata.creationTimestamp
~~~

Chọn một Pod đang Pending (nếu có), xem `describe pod` và lập bảng **node nào khớp/không khớp selector**, sau đó liệt kê các điều kiện khác cản scheduling. Không sửa manifest hay node thật chỉ để chứng minh lý thuyết.

## 9. Runbook chẩn đoán Pod Pending vì nodeSelector

### 9.1. Chuỗi kiểm tra theo bằng chứng

~~~mermaid
flowchart TD
    A["Pod Pending"] --> B{"Pod đã có spec.nodeName?"}
    B -->|Rồi| C["Điều tra kubelet, image, CNI, CSI/volume, init"]
    B -->|Chưa| D["Đọc PodScheduled condition + FailedScheduling Events"]
    D --> E{"Không node nào khớp nodeSelector?"}
    E -->|Có| F["So sánh template selector với Node labels + owner"]
    F --> G["Sửa label ở nguồn quản lý node pool HOẶC sửa template đúng quy trình"]
    E -->|Không| H{"Có node khớp nhưng còn lý do scheduling khác?"}
    H -->|Có| I["Requests, taints/tolerations, affinity, PVC topology, quota"]
    H -->|Không rõ| J["Kiểm tra generation, scheduling gates, scheduler profile/events"]
    G --> K["Đợi controller/scheduler hội tụ, xác minh Pod NODE và Ready"]
    I --> K
    J --> K
~~~

**Không bắt đầu bằng lệnh xóa Pod.** Nếu Deployment template vẫn yêu cầu label không có trên Node, Pod mới thay thế sẽ lại Pending.

### 9.2. Bước 1 — Xác nhận Pod thật sự chưa được schedule

~~~bash
kubectl config current-context
kubectl -n sched-lab get pods -o wide
kubectl -n sched-lab describe pod TEN_POD
kubectl -n sched-lab get pod TEN_POD -o yaml
~~~

Trong `status.conditions[]` tìm:

~~~yaml
# Trích đoạn status minh họa, không phải manifest để apply.
status:
  phase: Pending
  conditions:
    - type: PodScheduled
      status: "False"
      reason: Unschedulable
      message: "0/3 nodes are available: 3 node(s) didn't match Pod's node affinity/selector"
~~~

**Không coi chuỗi message trên là cố định**. Các phiên bản scheduler, cấu hình plugin và tổng số node khác nhau sẽ tạo lý do/từ ngữ khác nhau; quan trọng là nhóm nguyên nhân `node affinity/selector`.

Nếu `spec.nodeName` đã có giá trị, Pod đã được gán node và cần điều tra runtime; lỗi `ImagePullBackOff` không thể chữa bằng cách thay node label khi container đã kéo image trên node được chỉ định.

### 9.3. Bước 2 — Xem nodeSelector và các hard constraints khác

~~~bash
kubectl -n sched-lab get pod TEN_POD -o yaml
kubectl -n sched-lab get deployment selector-demo -o yaml

# Xem nhãn và taints của node nghi vấn.
kubectl get nodes -L training.example.com/pool,kubernetes.io/os
kubectl describe node TEN_NODE
~~~

Trong Pod spec, xét:

~~~text
spec.nodeSelector
spec.affinity.nodeAffinity
spec.affinity.podAffinity / podAntiAffinity
spec.tolerations
spec.topologySpreadConstraints
spec.schedulerName
spec.schedulingGates
spec.volumes / PVC references
spec.containers[].resources.requests
~~~

Không chỉ xem Deployment mới nhất: nếu Pod thuộc một ReplicaSet cũ giữa rollout, **Pod spec thực** có thể khác template hiện tại. Ghi Pod UID, ownerReferences và thời điểm tạo nếu cần.

### 9.4. Bước 3 — Tách loại lý do FailedScheduling

Ví dụ message **giả lập**:

~~~text
0/6 nodes are available:
  2 node(s) didn't match Pod's node affinity/selector,
  2 Insufficient cpu,
  2 node(s) had untolerated taint.
~~~

Phân tích:

| Nhóm bị loại | Giải nghĩa | Hướng sửa hợp lý |
| --- | --- | --- |
| Không khớp affinity/selector | Nhãn node hoặc biểu thức Pod không khớp | Xác minh tên key/value, nguồn quản lý label, policy lựa chọn pool |
| `Insufficient cpu/memory` | Requests của Pod không đủ chỗ trên node theo scheduler | Xem allocatable/requests, node capacity, scale node pool |
| Untolerated taint | Pod không có toleration phù hợp cho taint bắt buộc | Xác nhận có được phép dùng pool/node đó không trước khi thêm toleration |
| Volume node affinity conflict | PV/CSI topology không phù hợp với node có thể chọn | Xem PVC/PV/storage class/zone, không xóa PVC tùy tiện |
| Pod affinity/anti-affinity | Yêu cầu về vị trí Pod khác không thỏa | Xem nhãn Pod đối chiếu và topology domain |
| Scheduling gates | Pod bị tạm giữ chưa được đưa ra scheduling thông thường | Xem `spec.schedulingGates` và controller sở hữu gate |

**Về preemption:** việc evict Pod ưu tiên thấp có thể giải phóng CPU/RAM trong trường hợp phù hợp, nhưng **không thể biến một node không có label thành node khớp nodeSelector**. Đừng tăng PriorityClass hoặc ép preemption chỉ để vượt sai selector.

### 9.5. Bước 4 — Kiểm tra Node labels và khả năng tạo node mới

~~~bash
kubectl get nodes -l training.example.com/pool=app-lab -o wide
kubectl get nodes -L training.example.com/pool,kubernetes.io/os,kubernetes.io/arch
kubectl get nodes --show-labels
~~~

Đối với cluster có autoscaler:

- Node group/NodePool có khai báo label mới không?
- Node được scale-out gần nhất có label giống node hiện hữu không?
- Scale-up có bị giới hạn bởi quota, instance availability hoặc node group max size không?
- Pod có yêu cầu quá nhiều CPU/RAM hoặc volume/zone không thể đáp ứng ở pool đó không?

Tránh "chữa" bằng cách gắn nhãn lên bất kỳ node còn rảnh CPU, vì có thể phá chính sách OS, phần cứng, bảo mật hoặc workload placement.

### 9.6. Bước 5 — Xác minh kết quả sau sửa

~~~bash
kubectl -n sched-lab get pods -l app=selector-demo -o wide
kubectl -n sched-lab describe deployment selector-demo
kubectl -n sched-lab rollout status deployment/selector-demo --timeout=180s
kubectl get nodes -l training.example.com/pool=app-lab -o wide
~~~

Cần xác nhận **hai điều kiện độc lập**:

1. Pod mới đã được gán node thực sự thỏa selector và các policy.
2. Container và ứng dụng đã Ready/Available, không bị lỗi khi chạy.

**`rollout status` thành công** không tự chứng minh khả năng chịu lỗi node, đúng phiên bản cấu hình hoặc SLO của ứng dụng; cần theo dõi thêm request error rate, latency và phân bố replica.

## 10. Các tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân gợi ý | Điều tra trước khi thay đổi |
| --- | --- | --- |
| `0/3 nodes didn't match selector` | Key/value sai hoặc node pool chưa được label | So sánh Pod `spec.nodeSelector` và Node `metadata.labels` |
| Pod Pending dù node có label | Thiếu resource, taint, affinity, PVC constraint | `describe pod` và Events đầy đủ |
| Deployment `0/2 Ready` sau đổi selector | ReplicaSet mới cần pool không có node/capacity | `get rs/pods`, rollout conditions, node labels |
| Hai Pod cùng node dù replicas=2 | `nodeSelector` chỉ lọc pool, không spread | `get pods -o wide`, topology spread/anti-affinity |
| Node vừa mất label nhưng Pod vẫn Running | Ràng buộc được áp dụng khi scheduling | Pod UID/node, lịch thay label; không coi là bug |
| Node mới scale-out nhưng không có label | Node group template/provisioner thiếu label | Kiểm tra nguồn định nghĩa node pool |
| Pod bị `ImagePullBackOff` trên node khớp | Registry/image architecture/credentials | Image, Events, `kubernetes.io/arch`, registry |
| Node pool có taint `NoSchedule` | Pod chưa toleration | Node taints, Pod tolerations, owner policy |
| Pod dùng PVC Pending | PV/CSI/zone không khớp hoặc chưa provision | PVC/PV/StorageClass, volume binding mode |
| Pool chỉ có một node, rollout kẹt | Không đủ surge capacity hoặc PDB/affinity khác | Requests, strategy, capacity, topology |
| HPA tăng Pod nhưng Pod Pending | Capacity/node group không mở rộng theo selector | HPA, Cluster Autoscaler, requests, node labels |
| `nodeSelector` chứa `kubernetes.io/arch=amd64` nhưng image không chạy | Node thực không phù hợp hoặc image không hỗ trợ kiến trúc | Image manifest, node thật, runtime errors |
| Pod trên node label không còn đúng | Label thay đổi **sau** khi binding | Pod tuổi/UID, Node label history, rollout |
| Các namespace được phép dùng một pool được cho là "dedicated" | Label không là rào bảo mật; Pod khác có thể tự chọn | Admission/RBAC, taints, service accounts, policy |
| Gỡ nhãn thủ công rồi nó tự xuất hiện lại | Controller/GitOps/provider quản lý node metadata | Source of truth, node provisioning config |
| `kubectl label` báo đã tồn tại | Key đã có value và cần overwrite | Kiểm tra owner/value gốc; không tự thêm `--overwrite` |
| Pod yêu cầu pool không tồn tại nhưng autoscaler không thêm node | Provisioner không có node template phù hợp | NodePool/node group constraints, scale-up events |

### 10.1. Tình huống A — Sai chữ hoa/chữ thường

Deployment yêu cầu:

~~~yaml
nodeSelector:
  training.example.com/pool: App-Lab
~~~

nhưng Node có:

~~~text
training.example.com/pool=app-lab
~~~

**Không khớp**. Label values và keys phân biệt chính xác ký tự; `App-Lab` khác `app-lab`. Chuẩn hóa naming và dùng lệnh `get nodes -L` để đối chiếu, không dự đoán tên.

### 10.2. Tình huống B — Chọn Linux AMD64 nhưng pool chỉ có ARM64

Pod yêu cầu:

~~~yaml
nodeSelector:
  kubernetes.io/os: linux
  kubernetes.io/arch: amd64
  training.example.com/pool: app-lab
~~~

Node pool mang `linux/arm64`. Không có ứng viên khớp. Giải pháp có thể là:

- Build/publish image **multi-architecture** rồi xem xét thay constraint phù hợp.
- Bổ sung node AMD64 ở node pool được phép.
- Chuyển workload sang node group phù hợp với ABI/SDK.

**Không đổi nhãn hệ thống ARM64 thành AMD64** để ép scheduler; hardware không thay đổi theo nhãn.

### 10.3. Tình huống C — Chỉ có một node khớp, node đó quá tải

Trong cluster ba node, chỉ `worker-a` có `pool=app-lab`, nhưng đã dùng gần hết allocatable cho requests. Pod mới Pending với `Insufficient cpu`. Thêm `pool=app-lab` vào node database khác để tạo chỗ có thể phá sự cô lập tài nguyên.

Hướng đúng là xem **node pool policy**, scale thêm node cùng pool/cấu hình, điều chỉnh requests khi có bằng chứng hoặc chọn kế hoạch capacity khác.

### 10.4. Tình huống D — "Đã gắn label mà Pod vẫn Pending"

Sau khi gắn label:

~~~bash
kubectl get nodes -l training.example.com/pool=app-lab
kubectl -n sched-lab describe pod TEN_POD
~~~

nếu message chuyển từ `node affinity/selector` sang `untolerated taint`, điều đó cho thấy **một ràng buộc đã được giải quyết, còn ràng buộc khác**. Đừng tiếp tục gắn thêm nhãn; xem taint và quyền sử dụng pool.

### 10.5. Tình huống E — Gỡ label không làm Pod rời node

Một nhóm muốn chuyển API từ node pool cũ sang node pool mới và chỉ xóa nhãn trên node cũ. Pod cũ vẫn chạy, vì thay label không tự evict. Để chuyển có kiểm soát, nhóm cần:

1. Bảo đảm node pool mới sẵn sàng/có capacity.
2. Đổi **Pod template nodeSelector** trong source GitOps/Deployment sang pool mới.
3. Theo dõi RollingUpdate, readiness, Service và phiên bản đang phục vụ.
4. Xử lý graceful shutdown và PodDisruptionBudget phù hợp.
5. Chỉ gỡ nhãn pool cũ khi các workload liên quan đã được xử lý.

**Không xóa tất cả Pod production cùng lúc** để cưỡng ép "reschedule"; việc tạo Pod mới có thể bị kẹt và gây downtime.

### 10.6. Tình huống F — Pod mới được tạo nhưng không ở node mong muốn

Nếu Pod mới đã được schedule lên node mà bạn tin là không khớp selector, kiểm tra:

- Pod thuộc ReplicaSet/template nào, có đúng `nodeSelector` không?
- Node label tại **thời điểm scheduling** là gì; label đã thay đổi sau đó chưa?
- Có dùng `spec.nodeName` hoặc scheduler tùy chỉnh không?
- Bạn có đang nhìn nhầm Pod/namespace/context không?
- Node labels của cluster có bị tự động quản lý hoặc bị thay ngay không?

**Không kết luận scheduler lỗi chỉ từ ảnh chụp node label hiện tại** mà chưa đối chiếu thời gian tạo Pod và thay đổi metadata.

## 11. Sử dụng nodeSelector cho thiết kế production

### 11.1. Thiết kế nhãn theo nhóm khả năng, không theo Pod name

Thiết kế tốt:

~~~text
scheduling.example.com/pool=general
scheduling.example.com/pool=memory-optimized
scheduling.example.com/pool=accelerated
~~~

Không nên tạo label như:

~~~text
node-for-orders-pod-7=true
node-for-release-2026-11-29=true
~~~

Label quá gắn với instance/release làm hạ tầng khó tự phục hồi và autoscale. Node pool là khái niệm vận hành lâu dài; Pod/Deployment thay đổi theo release.

### 11.2. Hạn chế giá trị nhãn theo taxonomy

Ví dụ bảng quy ước:

| Key | Values được phép | Owner | Ý nghĩa |
| --- | --- | --- | --- |
| `scheduling.example.com/pool` | `general`, `batch`, `gpu` | Platform team | Nhóm tài nguyên được phân phối |
| `scheduling.example.com/storage-class` | `local-ssd`, `network` | Storage team | Khả năng node/thiết kế storage, cần kiểm chứng |
| `scheduling.example.com/lifecycle` | `on-demand`, `spot` | Infra team | Rủi ro node bị thu hồi |
| `scheduling.example.com/compliance` | `restricted`, `general` | Security + platform | Chỉ dùng khi nhãn có nguồn tin cậy và policy bổ sung |

Ở production, dùng prefix domain tổ chức thực và quy trình version hóa chính sách; bảng này chỉ là **ví dụ taxonomy**.

### 11.3. Taints cho dedicated pool

Nếu pool `gpu` phải hạn chế app thường:

1. Label `scheduling.example.com/pool=gpu` để workload GPU **chọn đúng node**.
2. Taint `dedicated=gpu:NoSchedule` để Pod thông thường **không tự đặt vào** nếu không toleration.
3. RBAC/admission kiểm soát **ai được khai báo toleration hoặc sử dụng pool**.
4. Resource quotas, RuntimeClass/driver checks và monitoring được vận hành riêng.

Taints/tolerations + labels hỗ trợ cách ly scheduling, nhưng **không biến node thành môi trường cô lập bảo mật hoàn chỉnh**.

### 11.4. Node labels và bảo mật chuỗi cung ứng

Node selector có thể được dùng để chạy workload có yêu cầu crypto/compliance trên một nhóm node được xác minh. Tuy nhiên:

- Nhãn không chứng minh node chạy đúng phần cứng/firmware hoặc đã đáp ứng tiêu chuẩn.
- Kubelet/node bị chiếm quyền có thể ảnh hưởng tính tin cậy metadata nếu admission/authorizer không đủ.
- Cần xác minh provenance của label, cấp quyền sửa node, NodeRestriction và policy chứng thực/attestation khi có yêu cầu cao.
- Không log thông tin định danh nội bộ hoặc thông tin nhạy cảm trong labels/annotations.

Node placement là **một thành phần** của chính sách an ninh, không phải bằng chứng compliance duy nhất.

### 11.5. Kế hoạch thay đổi nhãn node trong môi trường nhiều workload

Trước thay đổi:

- Kiểm kê Deployment/StatefulSet/DaemonSet/Job có `nodeSelector` hoặc affinity phụ thuộc key đó.
- Xem số Pod hiện có trên node và mức sử dụng requests/limits.
- Xem autoscaler, taints, labels do provider quản lý, topology/volume constraints.
- Dự đoán **Pod mới Pending** nếu key/value thay đổi.
- Kiểm tra change window, owner, approver, rollback plan.

Trong thay đổi:

- Thay **một nhóm node/pool nhỏ có kiểm soát** nếu phù hợp.
- Theo dõi Node labels, Pending Pods, `FailedScheduling`, workload Available/Ready.
- Tránh xóa/evict Pod đang chạy nếu không có kế hoạch capacity.

Sau thay đổi:

- Xác minh node mới scale-out mang label đúng.
- Kiểm tra rollout ở các workload dùng Pod template liên quan.
- Theo dõi Service error rate, latency, Pod scheduling delay và capacity.
- Cập nhật inventory/runbook/sơ đồ owner và rollback khi có bất thường.

## 12. Case study: chuyển HTTP API từ pool chung sang pool hiệu năng cao

Một API `orders-api` hiện có ba replica tại pool `general`. Nhóm muốn chuyển sang node pool `performance` để giảm độ trễ xử lý. Cả hai pool đều ở cùng cluster; có HPA và một Service làm điểm truy cập.

### 12.1. Phương án tưởng đúng nhưng có lỗi

Nhóm **gỡ** nhãn `pool=general` ở node cũ và **thêm** `pool=performance` ở vài node mới, nhưng giữ nguyên Deployment template `nodeSelector: general`.

Hậu quả có thể:

- Ba Pod cũ vẫn chạy trên node đã gỡ label.
- Khi Pod cũ bị xóa/scale, Pod mới vẫn yêu cầu `general` và có thể Pending.
- HPA tăng replica không giúp ích vì các Pod mới vẫn mang selector cũ.
- Service có thể suy giảm backend khi Pod cũ mất, bất chấp node performance còn rảnh.

**Lỗi gốc:** nhóm chỉ thay **Node labels**, chưa cập nhật **trạng thái mong muốn của Pod template**.

### 12.2. Quy trình có kiểm soát hơn

1. Xác minh node pool `performance` có labels, image architecture, taints, requests capacity, volume/network khả dụng.
2. Kiểm tra Deployment strategy như `maxSurge`/`maxUnavailable`, readiness/startup, thời gian warm-up, pod topology và SLO.
3. Trong source of truth, đổi `spec.template.spec.nodeSelector` sang `pool=performance` theo prefix thực tế.
4. Triển khai canary/rolling update khi được phép, quan sát Pod mới được gán đúng node, Ready/Available và ứng dụng còn phục vụ tốt.
5. Theo dõi HPA, cluster autoscaler và bổ sung capacity nếu Pod mới Pending vì requests.
6. Chỉ sau khi workload đã được chuyển thành công mới xem xét thay đổi labels/node pool cũ theo runbook.

### 12.3. Ví dụ trích đoạn Pod template

~~~yaml
# Chỉ là trích đoạn bên trong Deployment.spec.template.spec
nodeSelector:
  scheduling.example.com/pool: performance
containers:
  - name: api
    image: example.invalid/orders-api:v2
    resources:
      requests:
        cpu: 250m
        memory: 256Mi
~~~

Image `example.invalid/orders-api:v2` **không phải image thật**, không áp dụng trực tiếp. Bài toán là **đổi selector cùng kế hoạch capacity**, không phải tăng replicas hoặc ép Pod vào một node cố định.

### 12.4. Kiểm chứng sau rollout

~~~bash
# Ví dụ lệnh quan sát, thay namespace/names theo cluster được cấp quyền.
kubectl -n demo get deployment orders-api -o yaml
kubectl -n demo get pods -l app=orders-api -o wide
kubectl -n demo describe deployment orders-api
kubectl get nodes -L scheduling.example.com/pool
~~~

Điều kiện thành công phải bao gồm:

- Pod mới thuộc template/revision đúng.
- `spec.nodeName` của Pod trỏ đến node thuộc `performance` theo label/policy đáng tin.
- Số Pod Ready/Available đạt yêu cầu.
- Service/backend sẵn sàng; HTTP error rate/latency phù hợp.
- Node pool có khả năng mở rộng khi HPA tăng replica.
- Có phương án quay lại khi pool performance không đủ capacity.

## 13. Những ngộ nhận cần sửa

**"`nodeSelector` chạy trực tiếp Pod vào node."** Không. Nó **lọc** các node đủ điều kiện; scheduler và kubelet vẫn phải xử lý các bước khác.

**"Mỗi node khớp selector chỉ chạy một Pod của Deployment."** Không. Nhiều Pod có thể nằm trên cùng node; muốn một Pod mỗi node thường nghĩ đến DaemonSet.

**"Hai cặp key trong nodeSelector là phép OR."** Không. Chúng là **AND**; mọi cặp phải khớp.

**"Nếu node có label đúng thì Pod chắc chắn Running."** Không. Taints, requests, volume, admission và runtime vẫn có thể cản.

**"Gỡ label khỏi node tự đưa Pod cũ sang node khác."** Không. Pod đã schedule thường tiếp tục chạy; Pod mới mới bị ảnh hưởng.

**"Đổi `nodeSelector` trong Pod đang chạy sẽ reschedule nó."** Không. Hãy quản lý Pod template/controller và vòng đời tạo Pod mới.

**"Thay label node thành amd64 sẽ biến máy arm64 thành amd64."** Sai. Metadata không thay đổi kiến trúc CPU.

**"nodeSelector và node affinity ghi cùng lúc thì cái sau override cái trước."** Không. Các điều kiện cứng được kết hợp; chúng phải cùng thỏa.

**"Toleration buộc Pod phải chạy trên node có taint tương ứng."** Không. Toleration chỉ cho phép vượt một rào taint; dùng selector/affinity để thu hẹp nơi chạy.

**"Mọi node không mang label là lỗi."** Không. Node control-plane, Windows hoặc pool khác có thể **cố ý** không thuộc tập mục tiêu.

**"Node label là ranh giới bảo mật đáng tin tuyệt đối."** Không. Tính tin cậy phụ thuộc quyền sửa node, authorizer/admission và các control khác.

**"Cluster Autoscaler sẽ luôn tạo node đúng nhãn theo Pod Pending."** Không. Cần node group/NodePool template và khả năng cấp phát phù hợp.

**"Pod đã Running nghĩa là scheduling đã chọn đúng pool theo policy hiện hành."** Chưa đủ. Node label có thể đổi sau scheduling; cần đối chiếu thời điểm/template và trạng thái node.

## 14. Bài tập tự kiểm tra

### Bài tập 1 — AND hay OR?

Pod có:

~~~yaml
nodeSelector:
  kubernetes.io/os: linux
  training.example.com/pool: app-lab
~~~

Node A chỉ có `os=linux`; Node B chỉ có `pool=app-lab`; Node C có cả hai. Node nào khớp?

**Gợi ý đáp án:** Chỉ **Node C**. `nodeSelector` kết hợp các cặp key–value theo **AND**.

### Bài tập 2 — Thiếu key

Một node có `training.example.com/pool=app-lab` nhưng thiếu `kubernetes.io/arch`. Pod yêu cầu cả `pool=app-lab` và `arch=amd64`. Nó có hợp lệ không?

**Gợi ý đáp án:** **Không khớp nodeSelector** vì key `kubernetes.io/arch` bắt buộc không xuất hiện. Không tự gắn nhãn kiến trúc nếu chưa xác nhận phần cứng/nguồn quản lý.

### Bài tập 3 — Đặt selector ở đâu?

Trong Deployment, bạn đặt `nodeSelector` dưới `spec.selector.matchLabels` và thêm `training.example.com/pool=app-lab` ở đó. Đúng không?

**Gợi ý đáp án:** Sai mục tiêu. `spec.selector.matchLabels` chọn **Pod** của Deployment; nodeSelector phải nằm ở `spec.template.spec.nodeSelector`.

### Bài tập 4 — Một node, ba Pod

Deployment có `replicas: 3`, chỉ một node khớp selector và đủ tài nguyên. Có thể thấy cả ba Pod trên node đó không?

**Gợi ý đáp án:** **Có**. NodeSelector không quy định một Pod trên mỗi node hoặc buộc trải đều. Dùng topology spread/anti-affinity nếu muốn phân bố; DaemonSet cho bài toán per-node agent.

### Bài tập 5 — Pending nhưng node có nhãn

Pod chưa có `spec.nodeName`. Events: `2 nodes match selector, 2 Insufficient cpu`. Có cần thêm nhãn cho node khác không?

**Gợi ý đáp án:** Không tự quyết định như vậy. Scheduler đã tìm node khớp nhưng thiếu requests capacity. Cần kiểm tra allocatable, Pod requests và node pool capacity/scale-out theo chính sách.

### Bài tập 6 — Taint chặn Pod

Node có label `pool=gpu` và taint `dedicated=gpu:NoSchedule`. Pod có nodeSelector `pool=gpu` nhưng không có toleration. Có được schedule không?

**Gợi ý đáp án:** Thông thường **không**. Selector khớp nhưng taint chưa được toleration. Chỉ thêm toleration khi workload được phép dùng pool GPU.

### Bài tập 7 — Toleration có đủ?

Pod có toleration `dedicated=gpu:NoSchedule` nhưng không có nodeSelector/affinity. Nó có chắc vào GPU node không?

**Gợi ý đáp án:** Không. Toleration chỉ làm node có taint trở thành ứng viên nếu các điều kiện khác phù hợp; Pod vẫn có thể vào node thường.

### Bài tập 8 — Label thay sau scheduling

Pod A đã Ready trên node có `pool=app-lab`. Quản trị viên gỡ nhãn. Pod A có bắt buộc bị evict ngay không?

**Gợi ý đáp án:** **Không**. Label/nodeSelector là ràng buộc lúc schedule; Pod hiện hữu thường tiếp tục chạy. Pod **mới** cần selector sẽ không được chọn node đó nếu nhãn không còn.

### Bài tập 9 — HPA tăng nhưng Pending

HPA tăng Deployment từ 2 lên 8 replica. Pool khớp `nodeSelector` chỉ có capacity cho 3 replica; các Pod còn lại Pending. Điều gì cần xem?

**Gợi ý đáp án:** Resource requests, node pool templates, cluster autoscaler/node provisioning, taints và quota. HPA không tự thay Pod selector hoặc bảo đảm node mới được tạo đúng label.

### Bài tập 10 — Node mới không có label

Nhóm đã gắn nhãn thủ công cho ba node cũ; node autoscaler tạo thêm hai node không có nhãn. Vì sao Pod không chạy trên node mới?

**Gợi ý đáp án:** Nhãn không được cấu hình trong nguồn tạo node mới. Cần quản lý qua NodePool/node group/IaC thay vì chỉ sửa metadata các node hiện hữu.

### Bài tập 11 — Affinity thay thế cách chọn OR

Bạn muốn Pod vào node có `pool=app-lab` **hoặc** `pool=batch-lab`. `nodeSelector` với một cặp key có diễn đạt được không?

**Gợi ý đáp án:** Không. Dùng `nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution` với `operator: In` và values `[app-lab, batch-lab]` hoặc biểu thức/term phù hợp.

### Bài tập 12 — Selector với PVC

Pod yêu cầu `zone-b` qua nodeSelector nhưng PVC đã bind PV chỉ dùng ở `zone-a`. Có thể giải quyết bằng cách tăng CPU limit không?

**Gợi ý đáp án:** Không. Đây là mâu thuẫn về **topology/scheduling-storage**. Xem PV node affinity, StorageClass, binding mode và lựa chọn node/volume phù hợp; không xóa PVC nếu chưa hiểu dữ liệu.

### Bài tập 13 — Gắn nhãn node sản xuất

Bạn có quyền `kubectl label node` nhưng nhãn `scheduling.example.com/pool` trên node production đang có giá trị `database`. Có nên dùng `--overwrite` đổi thành `app` để thử Deployment không?

**Gợi ý đáp án:** Không. Nhãn có thể do platform team quản lý và nhiều workload phụ thuộc. Cần ownership/change request, đánh giá blast radius và node lab riêng.

### Bài tập 14 — Workload cần compliance

Một Pod có nodeSelector `compliance=restricted`. Có thể coi đó là đủ để bảo đảm dữ liệu chỉ chạy trên node đạt chuẩn không?

**Gợi ý đáp án:** Không. Phải xác minh nguồn tin cậy của label, NodeRestriction/authorizer, admission/RBAC, runtime/hardware policy và kiểm soát dữ liệu phù hợp.

### Bài tập 15 — Phân biệt hai trạng thái Pending

Pod X: `Pending` và `NODE=<none>`, Event `FailedScheduling`. Pod Y: `Pending` nhưng đã có node, Event `FailedMount`. Bạn xử lý giống nhau không?

**Gợi ý đáp án:** Không. Pod X kiểm tra scheduling constraints; Pod Y đã schedule, cần điều tra volume/CSI/kubelet. Sửa nodeSelector của Y chưa chắc liên quan lỗi.

### Bài tập 16 — Thay pool đúng quy trình

Deployment đang ở pool `general`, muốn chuyển sang `performance`. Chỉ gỡ label `general` khỏi node cũ có đủ không?

**Gợi ý đáp án:** Không. Pod cũ không tự di chuyển, Pod mới vẫn có thể yêu cầu `general`. Cần chuẩn bị pool mới, cập nhật **Pod template nodeSelector** ở nguồn quản lý, rollout, xác minh Ready/traffic rồi mới dọn nhãn cũ.

## 15. Checklist vận hành và tổng kết

### 15.1. Checklist trước khi khai báo `nodeSelector`

- [ ] Đã xác định **vì sao workload cần pool/node loại này**: OS, architecture, accelerator, capacity, topology hay compliance.
- [ ] Đã kiểm tra tên label key/value đúng chuẩn và có owner; không dùng prefix hệ thống cho nhãn tự quản.
- [ ] Đã đọc labels thực tế bằng `kubectl get nodes -L` hoặc `--show-labels`.
- [ ] Biết số node có thể thỏa selector **và capacity cho requests**.
- [ ] Biết các taints/tolerations, affinity, PV topology và admission policies còn áp dụng.
- [ ] Với Deployment, đặt `nodeSelector` ở `spec.template.spec`, không nhầm với Pod/Service selector.
- [ ] Đã tính tới số replica, rollout surge, failure domain và khả năng node pool autoscale.
- [ ] Node pool template/IaC sẽ cấp **cùng labels cho node mới**.
- [ ] Không dùng label chưa xác minh làm ranh giới bảo mật duy nhất.

### 15.2. Checklist trước khi đổi node label

- [ ] Context/cluster đúng; Node là tài nguyên **cluster-scoped**.
- [ ] Có quyền và phê duyệt, biết owner của nhãn hiện tại.
- [ ] Đã kiểm kê workload đang dùng key/value sẽ thay đổi.
- [ ] Đã đọc label gốc, node taints/conditions và Pod đang chạy.
- [ ] Không dùng `--overwrite` hoặc gỡ nhãn hệ thống khi không có runbook.
- [ ] Có kế hoạch phục hồi nhãn và đánh giá Pod **mới** sẽ Pending nếu nhãn biến mất.
- [ ] Có metrics theo dõi scheduling delay, Pending Pod, Ready replicas và node pool capacity.
- [ ] Nhãn được cập nhật tại **source of truth** để không mất sau thay node.

### 15.3. Checklist khi Pod Pending

- [ ] Xem `spec.nodeName` và `PodScheduled`: đã binding hay chưa?
- [ ] Xem `kubectl describe pod`/Events `FailedScheduling`, không suy luận từ STATUS một mình.
- [ ] So sánh `spec.nodeSelector` với label của node hiện tại, phân biệt chữ hoa/thường.
- [ ] Xem hard node affinity, taints/tolerations, requests, pod affinity, volume topology.
- [ ] Xác định node pool có node hợp lệ/capacity hoặc được autoscaler tạo thêm hay không.
- [ ] Sửa ở **đúng lớp nguyên nhân**, không xóa Pod hoặc gắn nhãn bừa lên node bất kỳ.
- [ ] Sau sửa, kiểm tra node thực được chọn, Pod Ready/Available và ứng dụng phục vụ đúng.

### 15.4. Bảng ghi nhớ nhanh

| Thành phần | Một câu giải thích |
| --- | --- |
| **Node label** | Metadata `key=value` mô tả hoặc phân loại node; cần owner và nguồn tin cậy |
| **`nodeSelector`** | Map **AND** các key–value bắt buộc khi scheduler chọn node cho Pod |
| **Node affinity** | Biểu thức chọn node linh hoạt hơn: **required** hoặc **preferred** |
| **Taints/tolerations** | Cơ chế chặn/cho phép Pod sử dụng node theo taint effect |
| **`spec.nodeName`** | Gán trực tiếp một node, thường không phù hợp để quản lý workload tự phục hồi |
| **Thay label Node** | Ảnh hưởng **lập lịch Pod mới**, không tự di chuyển Pod đang chạy |
| **Đổi Pod template selector** | Thay yêu cầu của **Pod mới**; với Deployment thường kích hoạt rollout |
| **Pod Pending** | Cần phân biệt chưa được schedule với đã gán node nhưng container/volume chưa sẵn sàng |

**Kết luận:** `nodeSelector` là công cụ mạnh vì **đơn giản và bắt buộc**: Pod chỉ được scheduler xét trên các node có những label phù hợp. Nhưng nó chỉ giải quyết **một phần của scheduling**, không tự tạo capacity, không vượt taint, không bảo đảm Pod Ready và không tự di dời Pod khi nhãn node thay đổi. Dùng label node có kiểm soát nghĩa là xác định owner, chuẩn hóa key/value, bảo vệ quyền sửa node, giữ nguồn cấu hình node pool nhất quán với autoscaler và quan sát kết quả thật qua **PodScheduled, nodeName, Events, Pod readiness và trạng thái ứng dụng**. Kết hợp đúng với Deployment/StatefulSet, Service, network, storage, RBAC và autoscaling sẽ giúp cluster Kubernetes hội tụ về trạng thái mong muốn mà vẫn vận hành an toàn.

